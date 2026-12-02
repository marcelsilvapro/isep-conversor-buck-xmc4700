#include "DAVE.h"
#include <stdbool.h>

/* --- Function Prototypes --- */
void check_frequency(void);
void PWM_percenttoraw(void);
void interrupt_ADC(void);

/* --- Safety Limits --- */
#define DUTY_MIN            0.0F     // Minimum allowed duty cycle (0%)
#define DUTY_MAX            0.85F    // Maximum allowed duty cycle (85%, protects gate driver)
#define VOUT_MAX_REFERENCE  14.0F    // Maximum output voltage reference (V)
#define VOUT_MIN_REFERENCE  0.0F     // Minimum output voltage reference (V)
#define MAX_KI              5000.0F  // Upper limit for integral gain
#define MIN_KI              0.0F     // Lower limit for integral gain (prevents positive feedback)
#define MAX_KP              5.0F     // Upper limit for proportional gain
#define MIN_KP              0.0F     // Lower limit for proportional gain (prevents positive feedback)

/* --- Calibrated PI Preset Values --- */
#define KP_CALIBRATED       0.01F   // Pre-calibrated Kp value loaded by Micrium preset button
#define KI_CALIBRATED       30.0F    // Pre-calibrated Ki value loaded by Micrium preset button

/* --- Global Variables  --- */
// PWM Variables
volatile uint32_t freq = 25000;          // Switching frequency (Hz)
uint32_t last_freq = 0;                  // Last frequency applied to timer (avoids repeated PWM_SetFreq calls)
volatile uint32_t duty = 0;              // Duty cycle in DAVE raw scale (0..10000 -> 0.00%..100.00%)
volatile uint8_t duty_percentage = 0;    // Duty cycle percentage (0..100%), synced in both open and closed loop
volatile uint64_t counter_pwm = 0;       // PWM cycle / ADC interrupt counter

// PI Controller Variables
volatile float vout_reference = 9.0F;    // Target output voltage (V)
volatile float kp = 0.01F;               // Proportional gain (start small for tuning)
volatile float ki = 0.0F;                // Integral gain (start at 0 for Ziegler-Nichols tuning)
volatile float ts = 1.0F / 25000.0F;     // Sampling period Ts = 1 / freq (s)

volatile float vadc = 0.0F;              // Voltage measured at ADC pin (0..3.3 V)
volatile float vout = 0.0F;              // Reconstructed Buck output voltage (V)
volatile float error = 0.0F;             // Current error: e[n] = Vref - Vout
volatile float prev_error = 0.0F;        // Previous iteration error: e[n-1]
volatile float pi_out = 0.0F;            // Raw PI controller output: u[n]
volatile float prev_pi_out = 0.0F;       // Previous saturated output: u[n-1] (anti-windup)
volatile float pi_out_sat = 0.0F;        // PI output after saturation [DUTY_MIN, DUTY_MAX]
volatile float duty_cycle = 0.0F;        // Normalized duty cycle applied (0.0..1.0)

// State & Operating Mode Flags
volatile bool system_on_off = true;       // Enables/disables PWM generation
volatile bool pwm_is_running = false;     // Indicates whether the PWM timer is currently active
volatile bool closed_loop = false;        // false = open-loop (manual) | true = closed-loop (PI)
volatile bool load_calibrated_pi = false; // One-shot Micrium button: loads KP_CALIBRATED and KI_CALIBRATED

/* --- Function Implementations --- */

/**
 * ADC end-of-conversion interrupt (hardware-triggered on every PWM_0 Period Match).
 * Reads the output voltage and, in closed-loop mode, computes and applies the new duty cycle via discrete PI.
 */
void interrupt_ADC(void)
{
    uint16_t result_adc = 0;
    counter_pwm++;

    // Read 12-bit ADC value (0..4095) and reconstruct real Buck output voltage
    result_adc = ADC_MEASUREMENT_GetResult(&ADC_MEASUREMENT_Vout);
    vadc = ((float)result_adc / 4095.0F) * 3.3F;
    vout = vadc * (113.770F / 14.97F);   // Inverse of voltage divider: (98.8 kOhm + 14.97 kOhm) / 14.97 kOhm

    // Clamp Micrium parameters to safe bounds (active in both open-loop and closed-loop)
    if (vout_reference > VOUT_MAX_REFERENCE)      vout_reference = VOUT_MAX_REFERENCE;
    else if (vout_reference < VOUT_MIN_REFERENCE) vout_reference = VOUT_MIN_REFERENCE;

    if (kp < MIN_KP)      kp = MIN_KP;
    else if (kp > MAX_KP) kp = MAX_KP;

    if (ki < MIN_KI)      ki = MIN_KI;
    else if (ki > MAX_KI) ki = MAX_KI;


    error = vout_reference - vout;

    if (closed_loop && pwm_is_running)
    {
        // 3. Discrete PI control law (trapezoidal / Tustin approximation)
        pi_out = prev_pi_out
               + kp * (error - prev_error)
               + ki * (ts * 0.5F) * (error + prev_error);
        prev_error = error;

        // 4. Output saturation and anti-windup (store saturated output in prev_pi_out)
        if (pi_out > DUTY_MAX)
        {
            pi_out_sat = DUTY_MAX;
        }
        else if (pi_out < DUTY_MIN)
        {
            pi_out_sat = DUTY_MIN;
        }
        else
        {
            pi_out_sat = pi_out;
        }

        prev_pi_out = pi_out_sat;
        duty_cycle = pi_out_sat;

        // Update PWM hardware duty cycle and sync percentage display for Micrium
        duty = (uint32_t)(duty_cycle * 10000.0F);
        duty_percentage = (uint8_t)(duty_cycle * 100.0F + 0.5F);
        PWM_SetDutyCycle(&PWM_0, duty);
    }
    else
    {
        // In open-loop mode, track current duty cycle for bumpless transition to closed-loop
        prev_error = 0.0F;
        duty_cycle = (float)duty / 10000.0F;
        prev_pi_out = duty_cycle;
    }
}

/**
 * Clamps the switching frequency within safe operating limits [10 kHz, 40 kHz].
 */
void check_frequency(void)
{
    if (freq < 10000U)
    {
        freq = 10000U;
    }
    else if (freq > 40000U)
    {
        freq = 40000U;
    }
}

/**
 * Converts duty_percentage (0..100%) to the DAVE PWM App raw scale (0..10000).
 */
void PWM_percenttoraw(void)
{
    if (duty_percentage > 100U)
    {
        duty_percentage = 100U;
    }
    duty = (uint32_t)duty_percentage * 100U;
}

int main(void)
{
    DAVE_STATUS_t status;
    status = DAVE_Init();                // Initialize clocks, PWM_0, and ADC_MEASUREMENT_0

    if (status != DAVE_STATUS_SUCCESS)
    {
        XMC_DEBUG("DAVE APPs initialization failed\n");
        while (1U) {}
    }

    while (1U)
    {
        // One-shot preset loader triggered from Micrium button (works even when PWM is stopped)
        if (load_calibrated_pi)
        {
            kp = KP_CALIBRATED;
            ki = KI_CALIBRATED;
            load_calibrated_pi = false;
        }

        if (system_on_off)
        {
            check_frequency();

            // In open-loop mode, update raw duty from duty_percentage (in closed-loop, the ISR owns duty)
            if (!closed_loop)
            {
                PWM_percenttoraw();
            }

            if (!pwm_is_running)
            {
                // Initial PWM startup: if starting directly in closed-loop, soft-start from 0%
                if (closed_loop)
                {
                    duty = 0U;
                    duty_percentage = 0U;
                    prev_error = 0.0F;
                    prev_pi_out = 0.0F;
                    duty_cycle = 0.0F;
                }

                PWM_SetFreq(&PWM_0, freq);
                ts = 1.0F / (float)freq;
                last_freq = freq;

                PWM_SetDutyCycle(&PWM_0, duty);
                PWM_Start(&PWM_0);
                pwm_is_running = true;
            }
            else
            {
                // Only update CCU4 timer frequency when 'freq' actually changes
                if (freq != last_freq)
                {
                    PWM_SetFreq(&PWM_0, freq);
                    ts = 1.0F / (float)freq;
                    last_freq = freq;
                }

                // In open-loop mode, apply the manual duty cycle set in Micrium
                if (!closed_loop)
                {
                    PWM_SetDutyCycle(&PWM_0, duty);
                }
            }
        }
        else
        {
            // Safe PWM shutdown: stop timer, clear counter/flags, and reset PI internal state
            if (pwm_is_running)
            {
                PWM_Stop(&PWM_0);
                XMC_CCU4_SLICE_ClearTimer(PWM_0.ccu4_slice_ptr);
                PWM_ClearEvent(&PWM_0, PWM_INTERRUPT_PERIODMATCH);
                counter_pwm = 0;
                prev_error = 0.0F;
                prev_pi_out = 0.0F;
                duty_cycle = 0.0F;
                pwm_is_running = false;
            }
        }
    }

    return 0;
}
