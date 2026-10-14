// =============================================================================
// tb_crc_unit.sv - Teste ESTRUTURAL apenas (BLOCKED-XICRC, ver crc_unit.sv e
// SPEC_GAPS.md SG-01). Sem vetor oficial, NAO valida valores numericos de
// CRC - apenas o que o Block Guide define: (1) crc_blocked_o permanece em
// alerta, (2) a unidade e deterministica, (3) o resultado tem 16 bits
// (rd = CRCx(rs1, rs2)[15:0]), (4) os tres blocos (8/16/32 bits de entrada)
// estao ligados ao mux - CRCB so enxerga rs2[7:0] e CRCH so rs2[15:0],
// (5) codigos de selecao da Tabela 11. Assim que o vetor oficial existir,
// substituir por tb_isa/tb_xicrc_golden.sv com os valores reais.
// =============================================================================
`include "rv32_defs.vh"
`include "tb_utils.vh"

module tb_crc_unit;
    logic [31:0] rs1, rs2, result;
    logic [3:0]  sel;
    logic         blocked;
    logic [31:0] r1, r_b, r_h, r_w;
    int errors = 0;

    crc_unit dut (.rs1_i(rs1), .rs2_i(rs2), .crc_sel_i(sel), .result_o(result), .crc_blocked_o(blocked));

    initial begin
        rs1 = 32'h0000_FFFF; rs2 = 32'h1234_56A5; sel = `CRC_CRCB; #1;
        `CHECK_TRUE("crc_blocked_o permanece ativo (SG-01)", blocked);

        // Determinismo: mesma entrada -> mesma saida
        r1 = result;
        rs1 = 32'h0000_FFFF; rs2 = 32'h1234_56A5; sel = `CRC_CRCB; #1;
        `CHECK_EQ("determinismo (mesma entrada)", result, r1);

        // Resultado de 16 bits nos tres modos
        sel = `CRC_CRCB; #1; r_b = result;
        sel = `CRC_CRCH; #1; r_h = result;
        sel = `CRC_CRCW; #1; r_w = result;
        `CHECK_TRUE("resultado de 16 bits (bits 31:16 = 0)",
                    r_b[31:16] == 16'd0 && r_h[31:16] == 16'd0 && r_w[31:16] == 16'd0);
        `CHECK_TRUE("CRCB/CRCH/CRCW nao sao todos identicos (tres blocos ligados ao mux)",
                    !(r_b == r_h && r_h == r_w));

        // Cada bloco usa so a sua parte da entrada
        rs2 = 32'hFFFF_FFA5; sel = `CRC_CRCB; #1;
        `CHECK_EQ("CRCB usa so rs2[7:0]", result, r_b);
        rs2 = 32'hFFFF_56A5; sel = `CRC_CRCH; #1;
        `CHECK_EQ("CRCH usa so rs2[15:0]", result, r_h);

        // Codigos de selecao exigidos pela Tabela 11 do Block Guide
        `CHECK_EQ("Tabela 11: CRCB = 4'h0", `CRC_CRCB, 4'h0);
        `CHECK_EQ("Tabela 11: CRCH = 4'h1", `CRC_CRCH, 4'h1);
        `CHECK_EQ("Tabela 11: CRCW = 4'h2", `CRC_CRCW, 4'h2);

        `TB_FINISH("tb_crc_unit (estrutural, NAO substitui vetor oficial)");
    end
endmodule
