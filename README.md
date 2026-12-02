# Conversor CC/CC Abaixador (Buck) com Controlo Digital PI — XMC4700

![Estado](https://img.shields.io/badge/Estado-Conclu%C3%ADdo-10B981?style=flat-square)
![MCU](https://img.shields.io/badge/MCU-Infineon%20XMC4700%20(ARM%20Cortex--M4)-0EA5E9?style=flat-square)
![Ferramentas](https://img.shields.io/badge/Tools-DAVE%204%20%C2%B7%20Micrium%20%C2%B7%20PLECS%20%C2%B7%20Python-6366F1?style=flat-square)

Projeto completo de **eletrónica de potência e controlo digital embebido**, abrangendo o dimensionamento analítico, simulação em **PLECS**, montagem em placa perfurada, controlo em malha aberta e **controlo digital PI em malha fechada** de um **conversor CC/CC abaixador (*Buck*) em Modo de Condução Contínua (MCC)** ($V_i = 18\text{ V} \to V_o = 9\text{ V}$ a $25\text{ kHz}$), implementado no microcontrolador **Infineon XMC4700** (ARM Cortex-M4) em **DAVE 4** com interface de supervisão em tempo real em **Micrium µC/Probe**.

Projeto académico desenvolvido no âmbito da unidade curricular **ELTRP-EC (Eletrónica de Potência)** da **Licenciatura em Engenharia Eletrotécnica e de Computadores (LEEC)** no **ISEP** (2026/2027).

---

## Demonstração em Tempo Real (Controlo PI — Micrium µC/Probe)

![Demonstração em tempo real do controlador PI no Micrium µC/Probe](docs/media/micrium_demo.gif)

- **Vídeo completo na bancada:** [Ver demonstração experimental em tempo real (MP4)](docs/media/demonstracao_bancada.mp4)

---

## Especificações e Dimensionamento (Etapa de Potência)

Conversor abaixador (*Buck*) com filtro LC, MOSFET **BS170**, díodo de recuperação rápida **1N4937**, *gate driver* opto-isolado **LTV-3120** (alimentação isolada de 15 V) e circuito de realimentação para o ADC (divisor resistivo $98{,}8\text{ k}\Omega / 14{,}97\text{ k}\Omega$ + filtro RC passa-baixo $30\text{ k}\Omega$, $10\text{ nF}$, $f_c \approx 370\text{ Hz}$):

| Parâmetro | Valor Dimensionado | Critério / Observação |
| :--- | :---: | :--- |
| **Tensão de Entrada ($V_i$)** | `18 V` | Definida para o grupo |
| **Tensão de Saída Nominal ($V_o$)** | `9 V` | Referência ajustável em malha fechada (`0 – 14 V`) |
| **Razão Cíclica Teórica ($D$)** | `50%` | $D = V_o / V_i$ (saturada em `[0; 85%]` por segurança) |
| **Frequência de Comutação ($f_{sw}$)** | `25 kHz` | $T_s = 40\text{ }\mu\text{s}$ · $f > f_{\text{crít}} = 9{,}09\text{ kHz}$ (`[10; 40] kHz`) |
| **Bobine ($L$)** | `3,3 mH` | $L > L_{\text{crít}} = 1{,}2\text{ mH}$ → **MCC garantido** |
| **Correntes na Bobine** | $\langle i_L \rangle = 75\text{ mA}$ · $\Delta i_L = 54{,}5\text{ mA}$ | $i_{L,\text{mín}} = 47{,}75\text{ mA} > 0$ · $i_{L,\text{máx}} = 102{,}25\text{ mA} < I_{\text{sat}}\,(320\text{ mA})$ |
| **Condensador de Saída ($C_{\text{out}}$)** | `100 µF` (protótipo) / `5 µF` (modelo PI) | Ondulação relativa $\ll 1\%$ |
| **Carga ($R_o$) & Shunt ($R_{\text{shunt}}$)** | `120 Ω (3 W)` · `0,33 Ω` | $P_o = 0{,}675\text{ W} \le 3\text{ W}$ · Shunt para medição de $i_L$ |
| **Driver Isolado (`LTV-3120`)** | $R_{\text{driver}} = 220\text{ }\Omega$ · $R_G = 39\text{ }\Omega$ | $I_F = 8{,}77\text{ mA} \in [7;\,16]\text{ mA}$ e $\le 10\text{ mA}$ (pino XMC4700) |
| **Sensorização ($V_{\text{out}}$ → ADC)** | $R_3 = 98{,}8\text{ k}\Omega$ · $R_4 = 14{,}97\text{ k}\Omega$ | Ganho inverso $k = 113{,}77 / 14{,}97 \approx 7{,}60$ (ADC 12-bit, `0–3,3 V`) |

---

## Controlo Digital PI em Malha Fechada (XMC4700 + PLECS)

### Lei de Controlo Discreto (Aproximação Trapezoidal / Tustin)
O controlador PI corre na rotina de interrupção `interrupt_ADC()` ([`firmware/malha_fechada/main.c`](firmware/malha_fechada/main.c)), disparada por hardware a cada *Period Match* do módulo **CCU4 PWM** à frequência de comutação ($f_{sw} = 25\text{ kHz}$, $T_s = 40\text{ }\mu\text{s}$):

$$e[n] = V_{\text{ref}}[n] - V_{\text{out}}[n]$$

$$u[n] = u[n-1] + K_p\big(e[n] - e[n-1]\big) + K_i \frac{T_s}{2}\big(e[n] + e[n-1]\big)$$

**Funcionalidades implementadas no firmware (`XMC4700`):**
- **Anti-windup e saturação segura:** saída limitada a `duty_cycle ∈ [0,0; 0,85]` antes de ser armazenada em `prev_pi_out`.
- **Transição suave (*bumpless transfer*):** em malha aberta, `prev_pi_out` acompanha continuamente o *duty cycle* atual, permitindo alternar entre malha aberta e malha fechada sem saltos bruscos.
- ***Soft-start* & Proteções:** arranque a 0% ao iniciar diretamente em malha fechada, limitação de referência (`0 – 14 V`), ganhos protegidos contra realimentação positiva e botão *one-shot* de *preset* calibrado (`Kp = 0.01`, `Ki = 30.0`).

### Sintonização em PLECS (Ziegler-Nichols + *Fine-Tuning*)
A partir do modelo discreto em `C-Script` ([`simulation/buck_converter_projeto_malha_fechada.plecs`](simulation/buck_converter_projeto_malha_fechada.plecs)), determinou-se o ganho crítico $K_{cu} = 0{,}04$ e o período crítico $T_u = 0{,}82\text{ ms}$ ($f_u \approx 1220\text{ Hz}$), seguido de *fine-tuning* para reduzir a excitação da ressonância LC ($f_0 \approx 1239\text{ Hz}$):

| Métrica (Degrau $9\text{ V} \to 12\text{ V}$) | Ziegler-Nichols ($K_p = 0{,}018$, $K_i = 26{,}3$) | *Fine-Tuning* A ($K_p = 0{,}01$, $K_i = 40$) | *Fine-Tuning* B ($K_p = 0{,}01$, $K_i = 45$) |
| :--- | :---: | :---: | :---: |
| **Tempo de estabelecimento ($0 \to 9\text{ V}$)** | $\approx 10\text{ ms}$ | $\approx 4\text{ ms}$ | $\approx 3{,}5\text{ ms}$ |
| **Tempo de estabelecimento ($9 \to 12\text{ V}$)** | $\approx 7\text{ ms}$ | $\approx 3\text{ ms}$ | $\approx 2{,}5\text{ ms}$ |
| ***Overshoot* máximo** | `0%` | `≈ 0%` | `≈ 1–1,5%` |
| **Erro estacionário** | `0 V` | `0 V` | `0 V` |
| **Pico de corrente $I_L$** | $\approx 0{,}15\text{ A}$ | $\approx 0{,}14\text{ A}$ | $\approx 0{,}145\text{ A}$ |

Na validação experimental em bancada, o *preset* conservador **$K_p = 0{,}01$, $K_i = 30{,}0$** assegurou excelente seguimento de referência com erro estacionário nulo e margem face a atrasos do *driver* e ruído do ADC.

---

## Interface Micrium µC/Probe & Validação Experimental

### Interface Gráfica Final (`micrium_projeto_controlo_v3.wspx`)
Permite comutar entre malha aberta e malha fechada (`CLOSED-LOOP PI`), ajustar frequência, *duty cycle* manual, referência `VOUT`, ganhos `KP` / `KI` em tempo real e observar a resposta temporal (`vout_reference` vs. `vout`):

![Interface Micrium µC/Probe v3 em funcionamento](docs/media/micrium_gui_v3.png)

### Montagem em Placa Perfurada e Bancada de Ensaios

| Vista Superior (Placa Perfurada) | Vista Inferior (Pistas de Soldadura) |
| :---: | :---: |
| ![Placa Perfurada — Topo](docs/media/placa_topo.jpg) | ![Placa Perfurada — Base](docs/media/placa_base.jpg) |

| Bancada de Ensaios (`18,0 V` / `14,9 V` + XMC4700 Relax Kit) |
| :---: |
| ![Montagem em Bancada](docs/media/bancada_ensaios.jpg) |

### Oscilogramas Experimentais (UNI-T UPO2072CS)

| Nó de Comutação ($25\text{ kHz}$, `6 V/div`, `10 µs/div`) | Corrente na Bobine via $R_{\text{shunt}}$ (MCC, `10 µs/div`) |
| :---: | :---: |
| ![Oscilograma Nó de Comutação](docs/media/osciloscopio_no_comutacao.jpg) | ![Oscilograma Corrente na Bobine](docs/media/osciloscopio_corrente_bobine.jpg) |

---

## Script de Dimensionamento Automático (`scripts/script_buck_auto.py`)

Script em **Python** desenvolvido para validar passo a passo o dimensionamento do conversor Buck (limites de potência, frequência crítica de MCC, saturação da bobine, escolha comercial E12 de $C_{\text{out}}$ e $R_{\text{driver}}$ e estimativa do *duty cycle* real):

```bash
python scripts/script_buck_auto.py 18 9 25
```

---

## Estrutura do Repositório

```text
isep-conversor-buck-xmc4700/
├── firmware/
│   ├── malha_aberta/                               # Projeto DAVE 4 inicial (controlo PWM manual)
│   └── malha_fechada/                              # Projeto DAVE 4 final (PWM + ADC + PI discreto)
│       └── main.c
├── micrium/
│   ├── micrium_setup_freq_duty_cnt.wspx            # Workspace Micrium v1 (malha aberta)
│   └── micrium_projeto_controlo_v3.wspx            # Workspace Micrium v3 final (malha aberta + PI)
├── simulation/
│   ├── Projeto_Conversor_CC_CC.plecs               # Modelo PLECS — malha aberta
│   └── buck_converter_projeto_malha_fechada.plecs  # Modelo PLECS — malha fechada (C-Script PI)
├── scripts/
│   └── script_buck_auto.py                         # Script Python de dimensionamento automático
├── docs/
│   ├── Apresentacao_Projeto_Controlo.pdf           # Especificação — Parte de Controlo
│   ├── Apresentacao_Projeto_Potencia.pdf           # Especificação — Parte de Potência
│   ├── Dimensionamento_Parte_Potencia.pdf          # Cálculos manuscritos (Vi = 18 V)
│   ├── Resumo_Sintonizacao_Controlador_PI.pdf      # Sintonização Ziegler-Nichols + Fine-Tuning
│   ├── datasheets/                                 # BS170, 1N4937, LTV-3120, Bobine 3,3 mH
│   └── media/                                      # Fotos da placa, bancada, oscilogramas, GIF e vídeo
├── .gitignore
└── README.md
```

---

## Ferramentas e Hardware

- **Microcontrolador:** Infineon **XMC4700 Relax Kit** (ARM Cortex-M4, 3,3 V, CCU4 PWM + ADC 12-bit)
- **Etapa de Potência:** MOSFET **BS170**, díodo rápido **1N4937**, *gate driver* opto-isolado **LTV-3120**, bobine **3,3 mH**, condensador **100 µF**, resistência de carga **120 Ω (3 W)**, *shunt* **0,33 Ω** e rede de sensorização/filtro RC
- **Software & Simulação:** **Infineon DAVE 4 IDE**, **Micrium µC/Probe**, **PLECS** e **Python 3**
- **Instrumentação:** Fonte DC dupla TENMA (`18 V` potência / `15 V` driver isolado) e osciloscópio UNI-T UPO2072CS

---

## Documentação

- [Resumo da Sintonização do Controlador PI em Malha Fechada (PDF)](docs/Resumo_Sintonizacao_Controlador_PI.pdf)
- [Dimensionamento da Etapa de Potência — Vi = 18 V (PDF)](docs/Dimensionamento_Parte_Potencia.pdf)
- [Apresentação do Projeto — Parte de Controlo (PDF)](docs/Apresentacao_Projeto_Controlo.pdf)
- [Apresentação do Projeto — Parte de Potência (PDF)](docs/Apresentacao_Projeto_Potencia.pdf)

---

## Contexto Académico

- **Instituição:** Instituto Superior de Engenharia do Porto (ISEP)
- **Curso:** Licenciatura em Engenharia Eletrotécnica e de Computadores (LEEC)
- **Unidade Curricular:** Eletrónica de Potência (ELTRP-EC) — 2026/2027
