// =============================================================================
// soc_top.sv - Top FUNCIONAL de simulacao: core + address_decoder + IMEM/DMEM
// comportamentais (Figura 2 do Block Guide). E o alvo usado por toda a
// verificacao (unit/ISA/firmware). O top FISICO de submissao e chip_top.sv,
// que substitui IMEM/DMEM pela estrategia de memoria fisica (macro/template)
// quando definida pela organizacao - ver SPEC_GAPS.md item SG-02.
// =============================================================================
`include "rv32_defs.vh"

module soc_top #(
    parameter IMEM_DEPTH_WORDS = 4096,
    parameter DMEM_DEPTH_WORDS = 2048,
    parameter IMEM_HEXFILE     = ""
) (
    input  logic clk_i,
    input  logic rst_i,

    // Diagnostico exportado para testbench (scoreboard/logs)
    output logic [31:0] pc_dbg_o,
    output logic [3:0]  state_dbg_o,
    output logic         halt_o,
    output logic         illegal_o
);

    // nucleo <-> decodificador (nomes da Figura 4)
    logic [31:0] core_address, core_wdata, core_rdata;
    logic         core_oe, core_we;
    logic [3:0]  core_bw;

    // decodificador <-> memorias
    logic [31:0] dmem_address, imem_address;
    logic         dmem_we, dmem_oe, imem_oe;
    logic [3:0]  dmem_bw;
    logic [31:0] imem_rdata, dmem_rdata;

    rv32_core u_core (
        .clk_i       (clk_i),
        .rst_i       (rst_i),
        .address_o   (core_address),
        .data_o      (core_wdata),
        .data_i      (core_rdata),
        .oe_o        (core_oe),
        .we_o        (core_we),
        .bw_o        (core_bw),
        .pc_dbg_o    (pc_dbg_o),
        .state_dbg_o (state_dbg_o),
        .halt_o      (halt_o),
        .illegal_o   (illegal_o)
    );

    address_decoder u_decoder (
        .address_i      (core_address),
        .we_i           (core_we),
        .oe_i           (core_oe),
        .bw_i           (core_bw),
        .dmem_address_o (dmem_address),
        .dmem_we_o      (dmem_we),
        .dmem_oe_o      (dmem_oe),
        .dmem_bw_o      (dmem_bw),
        .dmem_data_i    (dmem_rdata),
        .imem_address_o (imem_address),
        .imem_oe_o      (imem_oe),
        .imem_data_i    (imem_rdata),
        .data_o         (core_rdata)
    );

    imem #(
        .DEPTH_WORDS(IMEM_DEPTH_WORDS),
        .BASE_ADDR  (`IMEM_BASE),
        .HEXFILE    (IMEM_HEXFILE)
    ) u_imem (
        .addr_i  (imem_address),
        .oe_i    (imem_oe),
        .rdata_o (imem_rdata)
    );

    dmem #(
        .DEPTH_WORDS(DMEM_DEPTH_WORDS),
        .BASE_ADDR  (`DMEM_BASE)
    ) u_dmem (
        .clk_i   (clk_i),
        .addr_i  (dmem_address),
        .oe_i    (dmem_oe),
        .we_i    (dmem_we),
        .bw_i    (dmem_bw),
        .wdata_i (core_wdata),
        .rdata_o (dmem_rdata)
    );

endmodule
