// =============================================================================
// tb_crc_unit.sv - CRCB/CRCH/CRCW com os vetores do firmware oficial da Fase 2
// (secao _rvbl2_crc_test): estado 0xFFFF + bytes 12 34 56 78 90 AB CD EF deve
// dar 0x1E82 por CRCB (8 bytes), CRCH (4 meias palavras) e CRCW (2 palavras).
// Semantica: rd = CRC(dado = rs1, estado = rs2[15:0]); CRC-16/CCITT-FALSE,
// byte mais significativo primeiro. Alem dos vetores oficiais, compara 20000
// entradas aleatorias com uma referencia bit a bit escrita aqui, que segue a
// definicao do CRC e nao a forma compacta usada no RTL.
// =============================================================================
`include "rv32_defs.vh"
`include "tb_utils.vh"

module tb_crc_unit;
    logic [31:0] rs1, rs2, result;
    logic [3:0]  sel;
    logic         blocked;
    logic [15:0] st;
    int errors = 0, mismatches = 0;

    crc_unit dut (.rs1_i(rs1), .rs2_i(rs2), .crc_sel_i(sel), .result_o(result), .crc_blocked_o(blocked));

    // Referencia: CRC-16 0x1021 bit a bit sobre os n bytes baixos de data,
    // do byte mais significativo para o menos significativo.
    function automatic [15:0] ref_crc(input [15:0] state, input [31:0] data, input int nbytes);
        logic [15:0] crc;
        crc = state;
        for (int k = nbytes - 1; k >= 0; k--) begin
            crc = crc ^ {data[k*8 +: 8], 8'h00};
            for (int i = 0; i < 8; i++) crc = crc[15] ? ((crc << 1) ^ 16'h1021) : (crc << 1);
        end
        return crc;
    endfunction

    task automatic step(input [3:0] s, input [31:0] data);
        sel = s; rs1 = data; rs2 = {16'hDEAD, st}; #1;   // rs2[31:16] deve ser ignorado
        st = result[15:0];
    endtask

    initial begin
        // ---- vetores oficiais -------------------------------------------------
        st = 16'hFFFF;
        step(`CRC_CRCB, 32'h12); step(`CRC_CRCB, 32'h34); step(`CRC_CRCB, 32'h56);
        step(`CRC_CRCB, 32'h78); step(`CRC_CRCB, 32'h90); step(`CRC_CRCB, 32'hAB);
        step(`CRC_CRCB, 32'hCD); step(`CRC_CRCB, 32'hEF);
        `CHECK_EQ("CRCB x8 (12..EF) = 0x1E82 (firmware oficial)", st, 16'h1E82);

        st = 16'hFFFF;
        step(`CRC_CRCH, 32'h1234); step(`CRC_CRCH, 32'h5678);
        step(`CRC_CRCH, 32'h90AB); step(`CRC_CRCH, 32'hCDEF);
        `CHECK_EQ("CRCH x4 (1234..CDEF) = 0x1E82 (firmware oficial)", st, 16'h1E82);

        st = 16'hFFFF;
        step(`CRC_CRCW, 32'h1234_5678); step(`CRC_CRCW, 32'h90AB_CDEF);
        `CHECK_EQ("CRCW x2 (12345678, 90ABCDEF) = 0x1E82 (firmware oficial)", st, 16'h1E82);

        // ---- propriedades do Block Guide ---------------------------------------
        `CHECK_EQ("crc_blocked_o = 0 (parametros oficiais publicados)", blocked, 1'b0);
        rs2 = 32'h0000_FFFF;
        sel = `CRC_CRCB; rs1 = 32'hFFFF_FF12; #1;
        `CHECK_EQ("CRCB usa so rs1[7:0]", result, {16'd0, ref_crc(16'hFFFF, 32'h12, 1)});
        sel = `CRC_CRCH; rs1 = 32'hFFFF_1234; #1;
        `CHECK_EQ("CRCH usa so rs1[15:0]", result, {16'd0, ref_crc(16'hFFFF, 32'h1234, 2)});
        sel = 4'd3; #1;
        `CHECK_EQ("selecao fora da Tabela 11 -> 0", result, 32'd0);
        `CHECK_EQ("Tabela 11: CRCB = 4'h0", `CRC_CRCB, 4'h0);
        `CHECK_EQ("Tabela 11: CRCH = 4'h1", `CRC_CRCH, 4'h1);
        `CHECK_EQ("Tabela 11: CRCW = 4'h2", `CRC_CRCW, 4'h2);

        // ---- aleatorio contra a referencia bit a bit ------------------------------
        for (int n = 0; n < 20000; n++) begin
            rs1 = $urandom; rs2 = $urandom; sel = n % 3; #1;
            if (result !== {16'd0, ref_crc(rs2[15:0], rs1, sel == 0 ? 1 : sel == 1 ? 2 : 4)})
                mismatches++;
        end
        `CHECK_EQ("20000 vetores aleatorios iguais a referencia bit a bit", mismatches, 0);

        `TB_FINISH("tb_crc_unit");
    end
endmodule
