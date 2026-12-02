#include "DAVE.h"
#include <stdbool.h>

/* --- Function Prototypes --- */
void PWM_INT(void);
void check_frequency(void);
void PWM_percenttoraw(void);

/* --- Global Variables --- */
uint32_t freq = 10000;
uint32_t duty = 2000;
uint8_t duty_percentage = 0;
uint64_t counter_pwm = 0;
bool system_on_off = true;
bool pwm_is_running = false;

/* --- Function Implementations --- */

void PWM_INT(void) {
    counter_pwm++;
}

void check_frequency(void) {
    if (freq < 10000) {
        freq = 10000;
    }
    else if (freq > 40000) {
        freq = 40000;
    }
}

void PWM_percenttoraw(void) {
	if(duty_percentage < 0){
		duty_percentage = 0;
	}
	else if (duty_percentage > 100) {
        duty_percentage = 100;
    }
    duty = (uint32_t)duty_percentage * 100U;
}

int main(void)
{
    DAVE_STATUS_t status;
    status = DAVE_Init();

    if (status != DAVE_STATUS_SUCCESS)
    {
        XMC_DEBUG("DAVE APPs initialization failed\n");
        while(1U) {}
    }

    while(1U)
    {
        if (system_on_off)
        {
            check_frequency();
            PWM_percenttoraw();

            if (!pwm_is_running)
            {
                PWM_SetFreq(&PWM_0, freq);
                PWM_SetDutyCycle(&PWM_0, duty);
                PWM_Start(&PWM_0);
                pwm_is_running = true;
            }
            else
            {
                PWM_SetFreq(&PWM_0, freq);
                PWM_SetDutyCycle(&PWM_0, duty);
            }
        }
        else
        {
            if (pwm_is_running)
            {
                PWM_Stop(&PWM_0);
                XMC_CCU4_SLICE_ClearTimer(PWM_0.ccu4_slice_ptr);
                PWM_ClearEvent(&PWM_0, PWM_INTERRUPT_PERIODMATCH);
                counter_pwm = 0;
                pwm_is_running = false;
            }
        }
    }
    return 0;
}

