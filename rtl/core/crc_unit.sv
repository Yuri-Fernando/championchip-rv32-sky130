// =============================================================================
// crc_unit.sv - Unidade CRCB/CRCH/CRCW (extensao custom Xicrc).
//
// *** STATUS: BLOCKED-XICRC ***  (ver SPEC_GAPS.md item SG-01 e DECISIONS.md)
//
// O que o Block Guide DEFINE e esta implementado aqui:
//   - CRC-16 calculado dentro do nucleo, sem latencia (combinacional);
//   - tres blocos, cada um com uma parte das entradas (8, 16 ou 32 bits), e
//     um multiplexador que escolhe o resultado pelo sinal de selecao da
//     unidade de controle (Tabela 11: 0 = CRCB, 1 = CRCH, 2 = CRCW);
//   - rd = CRCx(rs1, rs2)[15:0] (resultado de 16 bits, estendido com zeros).
//
// O que o guia NAO define (lacuna SG-01, nao preenchida por suposicao):
// polinomio, valor inicial, reflexao de entrada/saida, XOR final e qual
// operando e o estado do CRC e qual e o dado. Os parametros abaixo sao
// PLACEHOLDERS, trocaveis sem mudar a estrutura. Ate o material oficial:
//   - os valores numericos NAO devem ser tratados como corretos;
//   - crc_blocked_o fica permanentemente em 1'b1;
//   - nenhum teste depende do valor numerico (TEST_MATRIX.csv, linhas 45-47).
//
// Convencao assumida (NAO CONFIRMADA): rs1_i[15:0] = estado atual do CRC,
// rs2_i = dado de entrada (byte/half/word nos bits menos significativos,
// little-endian), resultado = novo estado do CRC.
// =============================================================================
`include "rv32_defs.vh"

module crc_unit #(
    parameter [15:0] POLY   = 16'h1021, // placeholder (CRC-16/CCITT) - NAO OFICIAL
    parameter        REFIN  = 1'b0,     // placeholder - NAO OFICIAL
    parameter        REFOUT = 1'b0,     // placeholder - NAO OFICIAL
    parameter [15:0] XOROUT = 16'h0000  // placeholder - NAO OFICIAL
) (
    input  logic [31:0] rs1_i,      // estado do CRC (assumido)
    input  logic [31:0] rs2_i,      // dado de entrada (assumido)
    input  logic [3:0]  crc_sel_i,  // `CRC_CRCB / `CRC_CRCH / `CRC_CRCW (Tabela 11)
    output logic [31:0] result_o,
    output logic         crc_blocked_o
);

    assign crc_blocked_o = 1'b1; // NUNCA remover sem vetor oficial fechado (SG-01)

    function automatic [7:0] bitrev8(input [7:0] din);
        integer k;
        begin
            for (k = 0; k < 8; k = k + 1) bitrev8[k] = din[7-k];
        end
    endfunction

    function automatic [15:0] bitrev16(input [15:0] din);
        integer k;
        begin
            for (k = 0; k < 16; k = k + 1) bitrev16[k] = din[15-k];
        end
    endfunction

    // CRC-16 bit-serial (MSB primeiro) sobre nbytes do dado
    function automatic [15:0] crc16_update(input [15:0] crc_in, input [31:0] data_in, input integer nbytes);
        reg [15:0] crc;
        reg [7:0]  byte_in;
        integer i, b;
        begin
            crc = crc_in;
            for (b = 0; b < nbytes; b = b + 1) begin
                byte_in = REFIN ? bitrev8(data_in[b*8 +: 8]) : data_in[b*8 +: 8];
                crc = crc ^ {byte_in, 8'h00};
                for (i = 0; i < 8; i = i + 1) begin
                    if (crc[15]) crc = (crc << 1) ^ POLY;
                    else         crc = crc << 1;
                end
            end
            crc16_update = (REFOUT ? bitrev16(crc) : crc) ^ XOROUT;
        end
    endfunction

    // ---- Tres blocos: entrada de 8, 16 e 32 bits -----------------------------
    logic [15:0] crc_b, crc_h, crc_w;
    assign crc_b = crc16_update(rs1_i[15:0], {24'd0, rs2_i[7:0]},  1);
    assign crc_h = crc16_update(rs1_i[15:0], {16'd0, rs2_i[15:0]}, 2);
    assign crc_w = crc16_update(rs1_i[15:0], rs2_i,                4);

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
