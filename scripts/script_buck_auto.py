#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de Dimensionamento Passo a Passo - Projeto Conversor CC/CC (Buck) - v2
ISEP - Departamento de Engenharia Eletrotécnica (DEE)
Alinhado com os limites da Interface Micrium / XMC4700 (10 kHz <= f <= 40 kHz e 0% <= D <= 100%)
"""

import math
import sys

# Valores comerciais padrão E12 para resistências (Ohm) e condensadores (uF)
E12_RESISTORS = [
    10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82,
    100, 120, 150, 180, 220, 270, 330, 390, 470, 560, 680, 820, 1000
]

E_CAPACITORS_UF = [
    0.47, 0.68, 1.0, 1.5, 2.2, 3.3, 4.7, 6.8,
    10.0, 15.0, 22.0, 33.0, 47.0, 68.0, 100.0, 150.0, 220.0, 330.0, 470.0
]


def escolher_condensador_comercial(c_min_uf, fator_seguranca=1.25):
    """Seleciona o condensador comercial imediatamente acima de c_min_uf * fator_seguranca."""
    alvo = c_min_uf * fator_seguranca
    for c in E_CAPACITORS_UF:
        if c >= alvo:
            return c
    return math.ceil(alvo)


def dimensionar_buck(vi, vo, f_khz=None):
    # =========================================================================
    # 1. PARÂMETROS FIXOS DO PROJETO (Potência + Controlo Micrium/XMC4700)
    # =========================================================================
    L = 3.3e-3            # Bobine = 3,3 mH
    Ro = 120.0            # Resistência de carga = 120 Ohm (3 W máx)
    R_shunt = 0.33        # Resistência de sensorização = 0,33 Ohm
    P_max_Ro = 3.0        # Potência máxima em Ro = 3 W
    I_sat = 0.32          # Corrente máxima de saturação da bobine = 0,32 A
    ripple_vo_max = 0.01  # Ondulação relativa máxima de Vo = 1% (0,01)
    f_min_pot = 2e3       # Limite inferior da Tabela IV (Potência) = 2 kHz
    f_min_ctrl = 10e3     # Limite inferior da GUI Micrium (Controlo) = 10 kHz
    f_max_proj = 40e3     # Limite superior (Potência e Controlo) = 40 kHz
    V_pwm = 3.3           # Tensão do microcontrolador XMC4700 = 3,3 V
    V_cc_drv = 15.0       # Alimentação isolada do driver LTV3120 = 15 V

    print("=" * 78)
    print("   DIMENSIONAMENTO PASSO A PASSO - CONVERSOR BUCK (POTÊNCIA + CONTROLO) - v2")
    print("=" * 78)
    print(f"Dados de Entrada:")
    print(f"  • Tensão de Entrada (Vi)         = {vi:.2f} V")
    print(f"  • Tensão de Saída pretendida (Vo)= {vo:.2f} V")
    print(f"  • Bobine (L)                     = {L*1e3:.2f} mH")
    print(f"  • Carga (Ro)                     = {Ro:.1f} Ω (Pmáx = {P_max_Ro:.1f} W)")
    print(f"  • Resistência Shunt (Rshunt)     = {R_shunt:.2f} Ω")
    print(f"  • Gama da GUI Micrium (Controlo) = 10,00 kHz <= f <= 40,00 kHz | 0% <= D <= 100%")
    print("-" * 78)

    # =========================================================================
    # PASSO 1: VERIFICAÇÃO DOS LIMITES DE TENSÃO E POTÊNCIA NA CARGA
    # =========================================================================
    print("\n[PASSO 1] Verificação das Especificações de Tensão, Corrente Média e Potência")
    if vi <= vo:
        print(f"  [ERRO] Num conversor abaixador (Buck), Vi ({vi} V) tem de ser superior a Vo ({vo} V)!")
        return

    vo_max_pot = math.sqrt(P_max_Ro * Ro)
    Io = vo / Ro
    Po = (vo ** 2) / Ro
    D = vo / vi

    # Estimativa da razão cíclica real em malha aberta compensando quedas típicas:
    # VF_1N4937 ~= 0,85 V, RDS(on)_BS170 ~= 1,2 Ohm, R_L_DCR ~= 0,5 Ohm, R_shunt = 0,33 Ohm
    VF_diodo = 0.85
    R_perdas = 1.2 + 0.5 + R_shunt
    D_comp_est = (vo + VF_diodo + Io * R_perdas) / (vi + VF_diodo)
    D_max_seguro = min(1.0, vo_max_pot / vi)

    print(f"  1.1. Tensão máxima admissível na carga devido a Pmáx = 3 W:")
    print(f"       Po = Vo² / Ro <= 3 W  <=>  Vo_máx = sqrt(3 * 120) = {vo_max_pot:.2f} V")
    status_vo = "OK" if (5.0 <= vo <= 25.0 and Po <= P_max_Ro) else "ATENÇÃO (Fora dos limites!)"
    print(f"       Verificação (5 V <= Vo <= 25 V e Po <= 3 W): {status_vo}")

    print(f"\n  1.2. Corrente média de saída e na bobine (regime permanente, Ic_méd = 0 A):")
    print(f"       Io = IL_méd = Vo / Ro = {vo:.2f} / {Ro:.1f} = {Io:.4f} A ({Io*1e3:.2f} mA)")

    print(f"\n  1.3. Potência dissipada na resistência de carga Ro:")
    print(f"       Po = Vo² / Ro = ({vo:.2f})² / {Ro:.1f} = {Po:.4f} W (Limite: <= {P_max_Ro:.1f} W) -> {'OK' if Po <= P_max_Ro else 'EXCEDE 3 W!'}")

    print(f"\n  1.4. Razão Cíclica (Duty Cycle - D) e Ajuste Manual no Micrium:")
    print(f"       • Modelo Ideal (para relatório): D_teórico = Vo / Vi = {vo:.2f} / {vi:.2f} = {D:.4f} ({D*100:.2f} %)")
    print(f"       • Estimativa real na bancada (compensando Rshunt, díodo e MOSFET): D_real ≈ {D_comp_est*100:.1f} %")
    print(f"       • Duty Cycle máximo seguro no Micrium (para Po <= 3 W): D_máx = {D_max_seguro*100:.1f} %")

    # =========================================================================
    # PASSO 2: CÁLCULO DA FREQUÊNCIA DE COMUTAÇÃO (MCC, SATURAÇÃO E MICRIUM)
    # =========================================================================
    print("\n[PASSO 2] Determinação da Frequência de Comutação (f)")
    print("  Critérios a respeitar simultaneamente:")
    print("    a) Modo de Condução Contínua (MCC):      IL_mín > 0 A")
    print("    b) Não saturação da bobine:              IL_máx <= Isat = 0,32 A")
    print("    c) Limites Potência + Controlo Micrium:  10 kHz <= f <= 40 kHz")

    f_crit_mcc = (Ro * (1.0 - D)) / (2.0 * L)
    print(f"\n  2.1. Frequência crítica para garantir Condução Contínua (IL_mín > 0):")
    print(f"       IL_mín = Io - ΔIL/2 > 0  <=>  Vo*(1 - D) / (2 * L * f) < Vo / Ro")
    print(f"       f > Ro * (1 - D) / (2 * L)")
    print(f"       f > {Ro:.1f} * (1 - {D:.4f}) / (2 * {L:.4f}) = {f_crit_mcc:.1f} Hz ({f_crit_mcc/1e3:.2f} kHz)")

    if Io >= I_sat:
        print(f"\n  [ERRO] A corrente média Io ({Io:.3f} A) já iguala ou excede Isat ({I_sat} A)!")
        return

    f_min_sat = (vo * (1.0 - D)) / (2.0 * L * (I_sat - Io))
    print(f"\n  2.2. Frequência mínima para evitar saturação da bobine (IL_máx <= {I_sat} A):")
    print(f"       IL_máx = Io + ΔIL/2 <= Isat  <=>  Vo*(1 - D) / (2 * L * f) <= Isat - Io")
    print(f"       f >= Vo * (1 - D) / [2 * L * (Isat - Io)]")
    print(f"       f >= {vo:.2f} * (1 - {D:.4f}) / [2 * {L:.4f} * ({I_sat:.2f} - {Io:.4f})] = {f_min_sat:.1f} Hz ({f_min_sat/1e3:.2f} kHz)")

    f_min_absoluta = max(f_min_pot, f_min_ctrl, f_crit_mcc, f_min_sat)
    print(f"\n  2.3. Intervalo válido para a frequência de comutação (Potência + Micrium):")
    print(f"       f_mín_global = máx(10,00 kHz [Micrium]; {f_crit_mcc/1e3:.2f} kHz [MCC]; {f_min_sat/1e3:.2f} kHz [Isat]) = {f_min_absoluta/1e3:.2f} kHz")

    if f_min_absoluta > f_max_proj:
        print(f"       [ATENÇÃO] f_mín_global ({f_min_absoluta/1e3:.2f} kHz) ultrapassa o limite máximo de 40 kHz!")
    else:
        print(f"       Intervalo admissível: [ {f_min_absoluta/1e3:.2f} kHz ; {f_max_proj/1e3:.2f} kHz ]")

    # Seleção da frequência de trabalho fixa
    if f_khz is not None:
        f = f_khz * 1e3
        if f < f_min_ctrl or f > f_max_proj:
            print(f"       [AVISO] A frequência inserida ({f/1e3:.2f} kHz) está fora da gama do Micrium [10; 40] kHz!")
    else:
        f_alvo = max(25e3, math.ceil((f_min_absoluta * 1.15) / 1000.0) * 1000.0)
        f = min(f_alvo, f_max_proj) if f_min_absoluta <= f_max_proj else f_max_proj

    T = 1.0 / f
    delta_IL = (vo * (1.0 - D)) / (L * f)
    IL_min = Io - (delta_IL / 2.0)
    IL_max = Io + (delta_IL / 2.0)

    print(f"\n  2.4. Verificação das correntes na bobine para f fixa escolhida = {f/1e3:.2f} kHz (T = {T*1e6:.2f} µs):")
    print(f"       ΔIL = [Vo * (1 - D)] / (L * f) = [{vo:.2f} * (1 - {D:.4f})] / ({L:.4f} * {f:.0f}) = {delta_IL:.4f} A ({delta_IL*1e3:.2f} mA)")
    print(f"       IL_mín = Io - ΔIL/2 = {Io:.4f} - {delta_IL/2:.4f} = {IL_min:.4f} A ({IL_min*1e3:.2f} mA) -> {'OK (> 0 A, MCC garantido)' if IL_min > 0 else 'FALHA (DCM!)'}")
    print(f"       IL_máx = Io + ΔIL/2 = {Io:.4f} + {delta_IL/2:.4f} = {IL_max:.4f} A ({IL_max*1e3:.2f} mA) -> {'OK (<= 0,32 A)' if IL_max <= I_sat else 'FALHA (> 0,32 A!)'}")

    # =========================================================================
    # PASSO 3: DIMENSIONAMENTO DO CONDENSADOR DE SAÍDA (Cout)
    # =========================================================================
    print("\n[PASSO 3] Dimensionamento do Condensador de Saída (Cout)")
    delta_Vo_max = ripple_vo_max * vo
    Cout_min = delta_IL / (8.0 * f * delta_Vo_max)
    Cout_min_uf = Cout_min * 1e6
    Cout_com_uf = escolher_condensador_comercial(Cout_min_uf, fator_seguranca=1.25)
    Cout_com = Cout_com_uf * 1e-6

    delta_Vo_real = delta_IL / (8.0 * f * Cout_com)
    ripple_rel_real = (delta_Vo_real / vo) * 100.0

    print(f"  3.1. Ondulação máxima absoluta permitida para Vo (1% de Vo):")
    print(f"       ΔVo_máx = 0,01 * Vo = 0,01 * {vo:.2f} = {delta_Vo_max:.4f} V ({delta_Vo_max*1e3:.1f} mV)")

    print(f"\n  3.2. Capacidade mínima teórica (Cout_mín para f = {f/1e3:.2f} kHz):")
    print(f"       ΔVo / Vo = (1 - D) / (8 * L * f² * Cout) <= 0,01")
    print(f"       Cout >= ΔIL / (8 * f * ΔVo_máx)")
    print(f"       Cout >= {delta_IL:.4f} / (8 * {f:.0f} * {delta_Vo_max:.4f}) = {Cout_min_uf:.2f} µF")

    print(f"\n  3.3. Escolha do valor comercial normalizado (com margem para tolerância e ESR):")
    print(f"       Cout escolhido = {Cout_com_uf:.1f} µF (Tensão nominal recomendada >= {max(25, int(math.ceil(vo*1.5/5.0)*5))} V)")
    print(f"       Ondulação teórica com Cout = {Cout_com_uf:.1f} µF:")
    print(f"       ΔVo = {delta_Vo_real*1e3:.2f} mV  |  ΔVo / Vo = {ripple_rel_real:.3f} % (<= 1% -> OK)")

    # =========================================================================
    # PASSO 4: DIMENSIONAMENTO DO CIRCUITO DE DRIVER (LTV3120) E GATE (RG)
    # =========================================================================
    print("\n[PASSO 4] Dimensionamento de Rdriver (Optoacoplador LTV3120) e RG (MOSFET BS170)")
    VF_min, VF_typ, VF_max = 1.20, 1.37, 1.80
    IF_min, IF_typ, IF_max = 7e-3, 10e-3, 16e-3

    R_drv_typ = (V_pwm - VF_typ) / IF_typ
    R_drv_min_typ = (V_pwm - VF_typ) / IF_max
    R_drv_max_typ = (V_pwm - VF_typ) / IF_min
    R_drv_min_wc = (V_pwm - VF_min) / IF_max
    R_drv_max_wc = (V_pwm - VF_max) / IF_min

    R_drv_com = min(E12_RESISTORS, key=lambda r: abs(r - R_drv_typ))
    IF_real_typ = (V_pwm - VF_typ) / R_drv_com
    P_Rdrv = (IF_real_typ ** 2) * R_drv_com

    print(f"  4.1. Especificações da Datasheet do LTV3120:")
    print(f"       • Corrente recomendada no LED de entrada (IF_ON): 7 mA <= IF <= 16 mA (Típico: 10 mA)")
    print(f"       • Tensão direta no LED (VF @ 10 mA): mín = 1,20 V | típ = 1,37 V | máx = 1,80 V")
    print(f"       • Tensão do sinal PWM do XMC4700 (VPWM): {V_pwm:.1f} V")

    print(f"\n  4.2. Cálculo da resistência Rdriver:")
    print(f"       Rdriver = (VPWM - VF) / IF")
    print(f"       • Para valores típicos (VF = 1,37 V, IF = 10 mA):")
    print(f"         Rdriver_típ = ({V_pwm:.1f} - {VF_typ:.2f}) / {IF_typ:.3f} = {R_drv_typ:.1f} Ω")
    print(f"       • Intervalo admissível (com VF_típ = 1,37 V): [{R_drv_min_typ:.1f} Ω ; {R_drv_max_typ:.1f} Ω]")
    print(f"       • Intervalo mais restritivo (pior caso VF_mín/VF_máx): [{R_drv_min_wc:.1f} Ω ; {R_drv_max_wc:.1f} Ω]")
    print(f"       • Valor comercial E12 escolhido: Rdriver = {R_drv_com} Ω")
    print(f"         -> Corrente resultante (VF = 1,37 V): IF = ({V_pwm:.1f} - {VF_typ:.2f}) / {R_drv_com} = {IF_real_typ*1e3:.2f} mA (Dentro de [7; 16] mA -> OK)")
    print(f"         -> Potência máxima em Rdriver: P = IF² * Rdriver = {P_Rdrv*1e3:.2f} mW (Resistência de 1/4 W é suficiente)")

    RG_escolhido = 47
    IG_pico = V_cc_drv / RG_escolhido
    print(f"\n  4.3. Escolha da resistência de Gate do MOSFET (RG):")
    print(f"       • Intervalo definido no enunciado: 39 Ω <= RG <= 100 Ω")
    print(f"       • Valor comercial E12 escolhido: RG = {RG_escolhido} Ω (também válidos: 39 Ω, 56 Ω, 68 Ω, 82 Ω, 100 Ω)")
    print(f"       • Pico máximo teórico de corrente na gate: IG_pico = 15 V / {RG_escolhido} Ω = {IG_pico:.3f} A (<= 2,5 A máx do LTV3120 -> OK)")

    # =========================================================================
    # PASSO 5: RESUMO FINAL DA TABELA IV E PARÂMETROS PARA A GUI MICRIUM
    # =========================================================================
    print("\n" + "=" * 78)
    print("   RESUMO FINAL (TABELA IV + PARÂMETROS DE OPERAÇÃO NO MICRIUM / DAVE 4)")
    print("=" * 78)
    print(f"  • Tensão de entrada (Vi)              : {vi:.2f} V")
    print(f"  • Tensão de saída (Vo)                : {vo:.2f} V")
    print(f"  • Frequência fixa dimensionada (f)    : {f/1e3:.2f} kHz (Gama Micrium: 10 a 40 kHz)")
    print(f"  • Razão cíclica teórica (D_teórico)   : {D*100:.2f} % (DAVE 4 int: {int(round(D*10000))} / 10000)")
    print(f"  • Razão cíclica estimada na bancada   : ~{D_comp_est*100:.1f} % (ajustar no Micrium até Vo = {vo:.2f} V)")
    print(f"  • Limite máximo de Duty Cycle (Pmáx)  : {D_max_seguro*100:.1f} % (Não exceder para Po <= 3 W)")
    print(f"  • Condensador de saída (Cout)         : >= {Cout_min_uf:.2f} µF  --> Comercial: {Cout_com_uf:.1f} µF")
    print(f"  • Resistência do driver (Rdriver)     : {R_drv_com} Ω (IF ≈ {IF_real_typ*1e3:.2f} mA)")
    print(f"  • Resistência de Gate (RG)            : {RG_escolhido} Ω (Intervalo: 39 Ω a 100 Ω)")
    print("=" * 78)


if __name__ == "__main__":
    print("Modo de utilização: pode passar Vi, Vo e opcionalmente f (em kHz) pela linha de comandos")
    print("Exemplo: python3 dimensionamento_buck_isep-v2.py 24 12 25\n")

    if len(sys.argv) >= 3:
        vi_in = float(sys.argv[1].replace(",", "."))
        vo_in = float(sys.argv[2].replace(",", "."))
        f_in = float(sys.argv[3].replace(",", ".")) if len(sys.argv) >= 4 else None
        dimensionar_buck(vi_in, vo_in, f_in)
    else:
        try:
            vi_str = input("Introduza a Tensão de Entrada Vi [V] (ex: 24): ").strip()
            vo_str = input("Introduza a Tensão de Saída Vo [V] (ex: 12): ").strip()
            f_str = input("Introduza a Frequência f [kHz] [10 a 40] (Enter para cálculo automático): ").strip()
            vi_in = float(vi_str.replace(",", ".")) if vi_str else 24.0
            vo_in = float(vo_str.replace(",", ".")) if vo_str else 12.0
            f_in = float(f_str.replace(",", ".")) if f_str else None
            dimensionar_buck(vi_in, vo_in, f_in)
        except EOFError:
            print("[Execução de demonstração automática com Vi = 24 V, Vo = 12 V, f = 25 kHz]\n")
            dimensionar_buck(24.0, 12.0, 25.0)
