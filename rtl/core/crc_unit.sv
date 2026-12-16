// =============================================================================
// crc_unit.sv - Unidade CRCB/CRCH/CRCW (extensao custom Xicrc).
//
// Semantica fechada pelo firmware oficial da Fase 2 (CCX_Brasil_Edition_
// Firmware_Stage_2, secao _rvbl2_crc_test; ver SPEC_GAPS.md SG-01 e ADR-020):
//   - `crcb rd, rs1, rs2`: rs1 = DADO, rs2[15:0] = estado atual do CRC;
//   - rd = novo estado, 16 bits estendidos com zeros;
//   - CRC-16/CCITT-FALSE: polinomio 0x1021, MSB primeiro, sem reflexao e sem
//     XOR final (o firmware encadeia o estado e parte de 0xFFFF);
//   - o byte MAIS significativo do dado e processado primeiro: CRCH 0x1234
//     processa 0x12 e depois 0x34; CRCW 0x12345678 processa 12, 34, 56, 78.
// Vetor oficial: estado 0xFFFF + bytes 12 34 56 78 90 AB CD EF = 0x1E82,
// por CRCB (8 bytes), CRCH (4 meias palavras) ou CRCW (2 palavras).
//
// Estrutura do Block Guide (secao 3.1): CRC-16 combinacional, sem latencia;
// tres blocos, cada um com uma parte da entrada (8, 16 ou 32 bits), e um
// multiplexador que escolhe o resultado pela Tabela 11 (0 = CRCB, 1 = CRCH,
// 2 = CRCW). Cada bloco e uma cadeia de crc16_byte (1, 2 ou 4 bytes).
// =============================================================================
`include "rv32_defs.vh"

// Um byte de CRC-16 (0x1021, MSB primeiro) em forma compacta de XORs; igual
// aos 8 passos bit a bit para todos os 2^24 pares estado/byte.
module crc16_byte (
    input  logic [15:0] crc_i,
    input  logic [7:0]  data_i,
    output logic [15:0] crc_o
);
    logic [7:0] t, x;
    assign t     = crc_i[15:8] ^ data_i;
    assign x     = t ^ {4'd0, t[7:4]};
    assign crc_o = {crc_i[7:0], 8'h00} ^ {x[3:0], 12'd0} ^ {3'd0, x, 5'd0} ^ {8'd0, x};
endmodule

module crc_unit (
    input  logic [31:0] rs1_i,      // dado (byte/meia palavra/palavra)
    input  logic [31:0] rs2_i,      // estado atual do CRC em [15:0]
    input  logic [3:0]  crc_sel_i,  // `CRC_CRCB / `CRC_CRCH / `CRC_CRCW (Tabela 11)
    output logic [31:0] result_o,
    output logic         crc_blocked_o
);

    // Parametros oficiais publicados: a unidade nao esta mais bloqueada.
    assign crc_blocked_o = 1'b0;

    logic [15:0] state;
    logic [15:0] crc_b, crc_h, crc_w;
    logic [15:0] h1, w3, w2, w1;
    assign state = rs2_i[15:0];

    // ---- Bloco CRCB: 8 bits --------------------------------------------------
    crc16_byte u_b0 (.crc_i(state), .data_i(rs1_i[7:0]),   .crc_o(crc_b));

    // ---- Bloco CRCH: 16 bits, byte alto primeiro ------------------------------
    crc16_byte u_h1 (.crc_i(state), .data_i(rs1_i[15:8]),  .crc_o(h1));
    crc16_byte u_h0 (.crc_i(h1),    .data_i(rs1_i[7:0]),   .crc_o(crc_h));

    // ---- Bloco CRCW: 32 bits, byte mais significativo primeiro ----------------
    crc16_byte u_w3 (.crc_i(state), .data_i(rs1_i[31:24]), .crc_o(w3));
    crc16_byte u_w2 (.crc_i(w3),    .data_i(rs1_i[23:16]), .crc_o(w2));
    crc16_byte u_w1 (.crc_i(w2),    .data_i(rs1_i[15:8]),  .crc_o(w1));
    crc16_byte u_w0 (.crc_i(w1),    .data_i(rs1_i[7:0]),   .crc_o(crc_w));

    // ---- Multiplexador de saida (Tabela 11) ------------------------------------
    always_comb begin
        case (crc_sel_i)
            `CRC_CRCB: result_o = {16'd0, crc_b};
            `CRC_CRCH: result_o = {16'd0, crc_h};
            `CRC_CRCW: result_o = {16'd0, crc_w};
            default:   result_o = 32'd0;
        endcase
    end

endmodule
