// =============================================================================
// lsu.sv - Load/Store Unit: interface entre o datapath do nucleo e a memoria,
// conforme a secao 3.3 e a Figura 3 do Block Guide.
//
// Os nomes das portas sao os da Figura 3. Na figura, o sufixo indica o lado
// de ORIGEM do sinal: core_*_o saem do datapath (entram na LSU), core_data_i
// volta ao datapath; mem_*_i / byte_write_i seguem para a memoria e
// mem_data_o vem da memoria.
//
//   datapath -> LSU : core_data_o (dado de store), core_address_o, op_size_o
//   LSU -> datapath : core_data_i (dado de load ja estendido)
//   LSU -> memoria  : mem_data_i, mem_address_i, byte_write_i[3:0]
//   memoria -> LSU  : mem_data_o
//
// op_size_o = funct3 da instrucao (LB/LH/LW/LBU/LHU ou SB/SH/SW). A mascara
// byte_write so tem efeito com o write enable da memoria (gerado pela
// unidade de controle e roteado pelo decodificador apenas para a DMEM).
// O alinhamento sub-word e resolvido aqui a partir de core_address_o[1:0].
// =============================================================================
`include "rv32_defs.vh"

module lsu (
    // lado do datapath (Figura 3)
    input  logic [31:0] core_data_o,
    input  logic [31:0] core_address_o,
    input  logic [2:0]  op_size_o,
    output logic [31:0] core_data_i,

    // lado da memoria (Figura 3)
    output logic [31:0] mem_data_i,
    output logic [31:0] mem_address_i,
    output logic [3:0]  byte_write_i,
    input  logic [31:0] mem_data_o
);

    logic [1:0]  addr_lsb;
    logic [15:0] half_sel;
    logic [7:0]  byte_sel;

    assign addr_lsb      = core_address_o[1:0];
    assign mem_address_i = core_address_o;

    // ---- Selecao de sub-campo para load ---------------------------------
    always_comb begin
        byte_sel = mem_data_o[addr_lsb*8 +: 8];
        half_sel = addr_lsb[1] ? mem_data_o[31:16] : mem_data_o[15:0];
    end

    // ---- Formatacao do load (extensao de sinal ou de zeros) ---------------
    always_comb begin
        case (op_size_o)
            `F3_LB:  core_data_i = {{24{byte_sel[7]}}, byte_sel};
            `F3_LBU: core_data_i = {24'd0, byte_sel};
            `F3_LH:  core_data_i = {{16{half_sel[15]}}, half_sel};
            `F3_LHU: core_data_i = {16'd0, half_sel};
            `F3_LW:  core_data_i = mem_data_o;
            default: core_data_i = mem_data_o;
        endcase
    end

    // ---- Formatacao do store (dado posicionado + byte write) --------------
    always_comb begin
        case (op_size_o)
            `F3_SB: begin
                mem_data_i   = {4{core_data_o[7:0]}};
                byte_write_i = 4'b0001 << addr_lsb;
            end
            `F3_SH: begin
                mem_data_i   = {2{core_data_o[15:0]}};
                byte_write_i = addr_lsb[1] ? 4'b1100 : 4'b0011;
            end
            `F3_SW: begin
                mem_data_i   = core_data_o;
                byte_write_i = 4'b1111;
            end
            default: begin
                mem_data_i   = core_data_o;
                byte_write_i = 4'b0000;
            end
        endcase
    end

endmodule
