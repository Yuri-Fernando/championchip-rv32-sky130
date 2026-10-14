// =============================================================================
// address_decoder.sv - Decodificador de enderecos (MMIO), conforme a secao
// 4.4 e a Figura 4 do Block Guide.
//
//   nucleo -> decodificador : address_i, we_i, oe_i, bw_i
//   para a DMEM             : dmem_address_o, dmem_we_o, dmem_oe_o, dmem_bw_o
//   para a IMEM             : imem_address_o, imem_oe_o   (sem write enable:
//                             a IMEM e ROM e nunca recebe escrita)
//   dado lido -> nucleo     : data_o (multiplexador IMEM/DMEM)
//
// Regras do guia: o endereco segue para os dispositivos ignorando os dois
// bits inferiores (alinhamento em 4 bytes); we so para a DMEM; bw so para a
// DMEM; oe para todos. Enderecos fora do mapa nao selecionam nenhuma memoria
// e data_o = 0 (protecao contra escrita fantasma).
// =============================================================================
`include "rv32_defs.vh"

module address_decoder (
    input  logic [31:0] address_i,
    input  logic         we_i,
    input  logic         oe_i,
    input  logic [3:0]   bw_i,

    output logic [31:0] dmem_address_o,
    output logic         dmem_we_o,
    output logic         dmem_oe_o,
    output logic [3:0]   dmem_bw_o,
    input  logic [31:0] dmem_data_i,

    output logic [31:0] imem_address_o,
    output logic         imem_oe_o,
    input  logic [31:0] imem_data_i,

    output logic [31:0] data_o
);

    logic in_imem, in_dmem;
    logic [31:0] word_address;

    assign in_imem = (address_i >= `IMEM_BASE) && (address_i <= `IMEM_END);
    assign in_dmem = (address_i >= `DMEM_BASE) && (address_i <= `DMEM_END);

    // endereco para os dispositivos, ignorando os dois bits inferiores
    assign word_address = {address_i[31:2], 2'b00};

    assign dmem_address_o = word_address;
    assign dmem_we_o      = in_dmem && we_i;
    assign dmem_oe_o      = in_dmem && oe_i;
    assign dmem_bw_o      = in_dmem ? bw_i : 4'b0000;

    assign imem_address_o = word_address;
    assign imem_oe_o      = in_imem && oe_i; // IMEM: we_i nunca chega (ROM)

    // multiplexador do dado lido
    assign data_o = in_imem ? imem_data_i :
                    in_dmem ? dmem_data_i :
                    32'd0;

endmodule
