// =============================================================================
// tb_lsu.sv - LSU com a interface da Figura 3 do Block Guide.
// Load: todos os offsets validos, extensao de sinal/zeros, 8/16/32 bits
// (exemplos da Tabela 12: 0xF4F3F2F1). Store: byte write e dado posicionado
// para todos os offsets (exemplo do guia: 0x12 em 0x10010002 -> bw=0100,
// dado 0x00120000). Endereco repassado a memoria.
// =============================================================================
`include "rv32_defs.vh"
`include "tb_utils.vh"

module tb_lsu;
    logic [31:0] core_data_o, core_address_o, core_data_i;
    logic [2:0]  op_size_o;
    logic [31:0] mem_data_i, mem_address_i, mem_data_o;
    logic [3:0]  byte_write_i;
    int errors = 0;

    lsu dut (
        .core_data_o(core_data_o), .core_address_o(core_address_o),
        .op_size_o(op_size_o), .core_data_i(core_data_i),
        .mem_data_i(mem_data_i), .mem_address_i(mem_address_i),
        .byte_write_i(byte_write_i), .mem_data_o(mem_data_o)
    );

    // Palavra de teste: bytes {b3,b2,b1,b0} = {0x80,0x02,0x81,0x7F}
    // b0=0x7F(+127) b1=0x81(-127 signed) b2=0x02 b3=0x80(-128 signed)
    localparam [31:0] WORD = 32'h8002_817F;

    task automatic run_load(input string desc, input [1:0] alsb, input [2:0] vf3, input [31:0] exp);
        begin
            core_address_o = 32'h1001_0000 | alsb; op_size_o = vf3; mem_data_o = WORD; #1;
            `CHECK_EQ(desc, core_data_i, exp);
        end
    endtask

    task automatic run_store(input string desc, input [1:0] alsb, input [2:0] vf3, input [3:0] exp_bw);
        begin
            core_address_o = 32'h1001_0000 | alsb; op_size_o = vf3; core_data_o = 32'hCAFEBABE; #1;
            `CHECK_EQ(desc, byte_write_i, exp_bw);
        end
    endtask

    initial begin
        // LB em cada offset (sign extend)
        run_load("LB off0 (+0x7F)", 2'b00, `F3_LB, 32'h0000_007F);
        run_load("LB off1 (-0x7F signed)", 2'b01, `F3_LB, 32'hFFFF_FF81);
        run_load("LB off2 (+0x02)", 2'b10, `F3_LB, 32'h0000_0002);
        run_load("LB off3 (-0x80 signed)", 2'b11, `F3_LB, 32'hFFFF_FF80);
        // LBU (zero extend)
        run_load("LBU off1", 2'b01, `F3_LBU, 32'h0000_0081);
        run_load("LBU off3", 2'b11, `F3_LBU, 32'h0000_0080);
        // LH (halfword, addr[1] seleciona metade)
        run_load("LH metade baixa (0x817F -> sign neg)", 2'b00, `F3_LH, 32'hFFFF_817F);
        run_load("LH metade alta (0x8002 -> sign neg)", 2'b10, `F3_LH, 32'hFFFF_8002);
        // LHU
        run_load("LHU metade baixa", 2'b00, `F3_LHU, 32'h0000_817F);
        run_load("LHU metade alta", 2'b10, `F3_LHU, 32'h0000_8002);
        // LW
        run_load("LW palavra completa", 2'b00, `F3_LW, WORD);

        // Exemplos da secao 3.3.1 do guia (memoria 0xF4F3F2F1 em 0x10010000)
        core_address_o = 32'h1001_0000; mem_data_o = 32'hF4F3_F2F1;
        op_size_o = `F3_LBU; #1; `CHECK_EQ("guia: lbu 0x10010000 = 0x000000F1", core_data_i, 32'h0000_00F1);
        op_size_o = `F3_LB;  #1; `CHECK_EQ("guia: lb  0x10010000 = 0xFFFFFFF1", core_data_i, 32'hFFFF_FFF1);
        op_size_o = `F3_LHU; #1; `CHECK_EQ("guia: lhu 0x10010000 = 0x0000F2F1", core_data_i, 32'h0000_F2F1);
        op_size_o = `F3_LH;  #1; `CHECK_EQ("guia: lh  0x10010000 = 0xFFFFF2F1", core_data_i, 32'hFFFF_F2F1);
        op_size_o = `F3_LW;  #1; `CHECK_EQ("guia: lw  0x10010000 = 0xF4F3F2F1", core_data_i, 32'hF4F3_F2F1);
        core_address_o = 32'h1001_0002; op_size_o = `F3_LBU; #1;
        `CHECK_EQ("guia: byte de 0x10010002 = 0x000000F3", core_data_i, 32'h0000_00F3);

        // Store: byte write por offset
        run_store("SB off0", 2'b00, `F3_SB, 4'b0001);
        run_store("SB off1", 2'b01, `F3_SB, 4'b0010);
        run_store("SB off2", 2'b10, `F3_SB, 4'b0100);
        run_store("SB off3", 2'b11, `F3_SB, 4'b1000);
        run_store("SH off0 (metade baixa)", 2'b00, `F3_SH, 4'b0011);
        run_store("SH off2 (metade alta)", 2'b10, `F3_SH, 4'b1100);
        run_store("SW", 2'b00, `F3_SW, 4'b1111);

        // Exemplo da secao 3.3.2: escrever 0x12 em 0x10010002
        core_address_o = 32'h1001_0002; op_size_o = `F3_SB; core_data_o = 32'h0000_0012; #1;
        `CHECK_EQ("guia: sb 0x12 em 0x10010002 -> byte write 0100", byte_write_i, 4'b0100);
        `CHECK_EQ("guia: dado posicionado 0x00120000 (byte 2)", mem_data_i & 32'h00FF_0000, 32'h0012_0000);

        // Endereco repassado a memoria
        `CHECK_EQ("mem_address_i = core_address_o", mem_address_i, 32'h1001_0002);

        `TB_FINISH("tb_lsu");
    end
endmodule
