// =============================================================================
// rv32_core.sv - Integracao do datapath multicycle RV32I_Zmmul_Xicrc.
// Registradores de estagio: pc_reg, ir_reg, alu_out_reg, mult_out_reg,
// crc_out_reg (ALUOut/MultOut/CrcOut sao "free-running", sem enable
// dedicado - ver banner de control_unit.sv). Nenhuma logica de decisao mora
// aqui: apenas fiacao + registradores (regra da secao 5 do Plano Mestre).
//
// Interface com o decodificador de enderecos: nomes da secao 4.4 / Figura 4
// do Block Guide (address_o, we_o, oe_o, bw_o) e barramentos de dados
// data_o (escrita) / data_i (leitura). Acessos de dados passam pela LSU
// (Figura 3); a busca de instrucao usa o PC diretamente.
// =============================================================================
`include "rv32_defs.vh"

module rv32_core (
    input  logic         clk_i,
    input  logic          rst_i,

    output logic [31:0]  address_o,
    output logic [31:0]  data_o,
    input  logic [31:0]  data_i,
    output logic          oe_o,
    output logic          we_o,
    output logic [3:0]   bw_o,

    // Diagnostico / evidencia (nao faz parte do contrato fisico obrigatorio)
    output logic [31:0]  pc_dbg_o,
    output logic [3:0]   state_dbg_o,
    output logic          halt_o,
    output logic          illegal_o
);

    // ---- Registradores de estagio ------------------------------------------
    logic [31:0] pc_reg, ir_reg;
    logic [31:0] alu_out_reg, mult_out_reg, crc_out_reg, link_reg;
    logic [31:0] mult_a_reg, mult_b_reg; // operandos registrados do multiplicador

    // ---- Fios de controle (control_unit) -----------------------------------
    logic [3:0] state;
    logic       pc_we, pc_sel_target, ir_we;
    logic [3:0] alu_sel, mult_sel, crc_sel;
    logic       alu_a_sel_pc, alu_b_sel_imm;
    logic [2:0] imm_type;
    logic       reg_we;
    logic [1:0] rd_sel;
    logic       rd_sel_pc4;
    logic       mem_oe, mem_we, mem_addr_sel_alu;

    // ---- Campos do IR --------------------------------------------------------
    wire [4:0] rs1_addr = ir_reg[19:15];
    wire [4:0] rs2_addr = ir_reg[24:20];
    wire [4:0] rd_addr  = ir_reg[11:7];
    wire [2:0] funct3   = ir_reg[14:12];
    wire       is_jalr_w = (ir_reg[6:0] == `OPC_JALR);

    // ---- Fios do datapath ------------------------------------------------------
    logic [31:0] rs1_rdata, rs2_rdata;
    logic [31:0] imm;
    logic [31:0] alu_a, alu_b, alu_result;
    logic         alu_zero;
    logic         branch_taken;
    logic [31:0] mult_result;
    logic [31:0] crc_result;
    logic         crc_blocked;
    logic [31:0] lsu_mem_data, lsu_mem_address;
    logic [3:0]  lsu_byte_write;
    logic [31:0] lsu_load_data;
    logic [31:0] pc_plus4, pc_target, rd_wdata;

    // ---- control_unit ------------------------------------------------------
    control_unit u_ctrl (
        .clk_i             (clk_i),
        .rst_i             (rst_i),
        .instr_i           (ir_reg),
        .branch_taken_i    (branch_taken),
        .state_o           (state),
        .pc_we_o           (pc_we),
        .pc_sel_target_o   (pc_sel_target),
        .ir_we_o           (ir_we),
        .alu_sel_o         (alu_sel),
        .mult_sel_o        (mult_sel),
        .crc_sel_o         (crc_sel),
        .alu_a_sel_pc_o    (alu_a_sel_pc),
        .alu_b_sel_imm_o   (alu_b_sel_imm),
        .imm_type_o        (imm_type),
        .reg_we_o          (reg_we),
        .rd_sel_o          (rd_sel),
        .rd_sel_pc4_o      (rd_sel_pc4),
        .mem_oe_o          (mem_oe),
        .mem_we_o          (mem_we),
        .mem_addr_sel_alu_o(mem_addr_sel_alu),
        .halt_o            (halt_o),
        .illegal_o         (illegal_o)
    );

    // ---- Regfile --------------------------------------------------------------
    regfile u_regfile (
        .clk_i      (clk_i),
        .rst_i      (rst_i),
        .rs1_addr_i (rs1_addr),
        .rs2_addr_i (rs2_addr),
        .rd_addr_i  (rd_addr),
        .rd_wdata_i (rd_wdata),
        .rd_we_i    (reg_we),
        .rs1_rdata_o(rs1_rdata),
        .rs2_rdata_o(rs2_rdata)
    );

    // ---- Gerador de imediato --------------------------------------------------
    imm_gen u_imm_gen (
        .instr_i    (ir_reg),
        .imm_type_i (imm_type),
        .imm_o      (imm)
    );

    // ---- ALU compartilhada ------------------------------------------------------
    assign alu_a = alu_a_sel_pc  ? pc_reg    : rs1_rdata;
    assign alu_b = alu_b_sel_imm ? imm       : rs2_rdata;

    alu u_alu (
        .a_i       (alu_a),
        .b_i       (alu_b),
        .alu_sel_i (alu_sel),
        .result_o  (alu_result),
        .zero_o    (alu_zero)
    );

    // ---- Comparador de branch --------------------------------------------------
    branch_cmp u_branch_cmp (
        .rs1_i    (rs1_rdata),
        .rs2_i    (rs2_rdata),
        .funct3_i (funct3),
        .taken_o  (branch_taken)
    );

    // ---- Multiplicador Zmmul ---------------------------------------------------
    // Operandos registrados (mult_a_reg/mult_b_reg, capturados no fim do DECODE):
    // tira a leitura do banco de registradores do caminho critico, que era
    // leitura de operando + multiplicacao 32x32 no mesmo ciclo (ADR-019). A FSM
    // e o numero de ciclos nao mudam: EX_MUL so multiplica.
    mult_unit u_mult (
        .a_i       (mult_a_reg),
        .b_i       (mult_b_reg),
        .mult_sel_i(mult_sel),
        .result_o  (mult_result)
    );

    // ---- CRC Xicrc (semantica oficial, ver crc_unit.sv) --------------------------
    crc_unit u_crc (
        .rs1_i         (rs1_rdata),
        .rs2_i         (rs2_rdata),
        .crc_sel_i     (crc_sel),
        .result_o      (crc_result),
        .crc_blocked_o (crc_blocked)
    );

    // ---- LSU (Figura 3): entre o datapath e a memoria ----------------------------
    lsu u_lsu (
        .core_data_o    (rs2_rdata),
        .core_address_o (alu_out_reg),
        .op_size_o      (funct3),
        .core_data_i    (lsu_load_data),
        .mem_data_i     (lsu_mem_data),
        .mem_address_i  (lsu_mem_address),
        .byte_write_i   (lsu_byte_write),
        .mem_data_o     (data_i)
    );

    // ---- PC: write centralizado no control_unit (risco R-07) --------------------
    assign pc_plus4  = pc_reg + 32'd4;
    assign pc_target = is_jalr_w ? {alu_result[31:1], 1'b0} : alu_result; // JALR: target[0]=0

    always_ff @(posedge clk_i) begin
        if (rst_i) pc_reg <= `PC_RESET;
        else if (pc_we) pc_reg <= pc_sel_target ? pc_target : pc_plus4;
    end

    // ---- IR: captura em FETCH ---------------------------------------------------
    always_ff @(posedge clk_i) begin
        if (rst_i) ir_reg <= 32'h0000_0013; // NOP
        else if (ir_we) ir_reg <= data_i;
    end

    // ---- Registradores de resultado (free-running, estilo ALUOut classico) ------
    // link_reg: captura pc_plus4 NO MESMO ciclo/borda em que pc_reg pode estar
    // sendo atualizado para o alvo do salto (EXEC_JUMP). Ambos usam o mesmo
    // valor pre-borda de pc_reg (semantica nao-blocante), entao link_reg fica
    // com PC_do_JAL+4 mesmo depois que pc_reg ja aponta para o destino - sem
    // isso, WB_ALU leria pc_plus4 do PC JA saltado (bug encontrado e corrigido
    // durante a verificacao ISA de JAL/JALR; ver DECISIONS.md).
    always_ff @(posedge clk_i) begin
        if (rst_i) begin
            alu_out_reg  <= 32'd0;
            mult_out_reg <= 32'd0;
            crc_out_reg  <= 32'd0;
            link_reg     <= 32'd0;
            mult_a_reg   <= 32'd0;
            mult_b_reg   <= 32'd0;
        end else begin
            alu_out_reg  <= alu_result;
            mult_out_reg <= mult_result;
            crc_out_reg  <= crc_result;
            link_reg     <= pc_plus4;
            mult_a_reg   <= rs1_rdata;
            mult_b_reg   <= rs2_rdata;
        end
    end

    // ---- Mux de escrita no regfile -----------------------------------------------
    always_comb begin
        if (rd_sel_pc4) rd_wdata = link_reg;
        else case (rd_sel)
            2'b00:   rd_wdata = alu_out_reg;
            2'b01:   rd_wdata = lsu_load_data;
            2'b10:   rd_wdata = mult_out_reg;
            2'b11:   rd_wdata = crc_out_reg;
            default: rd_wdata = alu_out_reg;
        endcase
    end

    // ---- Barramento para o decodificador de enderecos ------------------------------
    // busca de instrucao: endereco = PC; acesso a dados: endereco vindo da LSU
    assign address_o = mem_addr_sel_alu ? lsu_mem_address : pc_reg;
    assign data_o    = lsu_mem_data;
    assign oe_o      = mem_oe;
    assign we_o      = mem_we;
    assign bw_o      = mem_we ? lsu_byte_write : 4'b0000;

    // ---- Diagnostico --------------------------------------------------------------
    assign pc_dbg_o    = pc_reg;
    assign state_dbg_o = state;

    // ---- Assertions de invariantes (secao 6.1) - somente simulacao ---------------
`ifndef SYNTHESIS
    // x0 permanece zero
    // (garantido estruturalmente em regfile.sv; checagem redundante aqui)
    always_ff @(posedge clk_i) begin
        if (!rst_i) begin
            assert (u_regfile.rs1_addr_i != 5'd0 || rs1_rdata == 32'd0)
                else $error("[INVARIANT] x0 != 0 em rs1_rdata");
            assert (!(we_o && oe_o))
                else $error("[INVARIANT] we_o e oe_o simultaneos");
            assert (!we_o || (bw_o != 4'b0000))
                else $error("[INVARIANT] escrita sem byte write");
        end
    end
`endif

endmodule
