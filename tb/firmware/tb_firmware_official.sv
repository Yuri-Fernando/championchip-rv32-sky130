// =============================================================================
// tb_firmware_official.sv - Firmware OFICIAL de validacao da Fase 2
// (CCX_Brasil_Edition_Firmware_Stage_2) sobre soc_top, no RTL ou na netlist.
//
// O firmware nao termina com EBREAK: ele grava o resultado em x4
// (0x00000000 = PASS, 0xFFFFFFFF = FAIL) e fica em `j .` (0x004003EC no PASS,
// 0x004003F4 no FAIL; ver tools/fetch_official_firmware.py). O fim e
// detectado quando o mesmo PC e buscado duas vezes seguidas.
//
// RTL: x4 e reconstruido observando a escrita no banco de registradores
// (referencia hierarquica ao write-back do nucleo). Netlist (GATE_LEVEL): nao
// ha hierarquia interna; o criterio e o laco final, que so e alcancado por
// all_good (`li x4, 0` seguido de `j .`), mais a copia de memoria na DMEM.
//
// Imagem: firmware/official/firmware.hex (baixada por
// tools/fetch_official_firmware.py; nao versionada).
// =============================================================================
`include "rv32_defs.vh"
`include "tb_utils.vh"

module tb_firmware_official;
    localparam logic [31:0] PASS_PC = 32'h0040_03EC;
    localparam logic [31:0] FAIL_PC = 32'h0040_03F4;

    logic clk = 0, rst;
    logic [31:0] pc, x4;
    logic [3:0]  state;
    logic        halt, illegal, x4_written;
    int errors = 0;

    soc_top #(
        .IMEM_DEPTH_WORDS(4096),
        .DMEM_DEPTH_WORDS(2048),
        .IMEM_HEXFILE("firmware/official/firmware.hex")
    ) dut (
        .clk_i(clk), .rst_i(rst),
        .pc_dbg_o(pc), .state_dbg_o(state), .halt_o(halt), .illegal_o(illegal)
    );

`ifndef CLK_HALF
    `define CLK_HALF 5
`endif
    always #(`CLK_HALF) clk = ~clk;

`ifdef SDF_ANNOTATE
    // Atrasos reais pos-layout no core (SDF do OpenLane, por corner); ver
    // scripts/core/gls_sdf.sh.
    initial begin : sdf_annotate_core
        string sdf_file;
        if ($value$plusargs("SDF=%s", sdf_file)) $sdf_annotate(sdf_file, dut.u_core);
    end
`endif

`ifndef GATE_LEVEL
    // Copia arquitetural de x4: so muda quando uma instrucao escreve em x4.
    always @(posedge clk) begin
        if (rst) begin
            x4 <= 32'd0;
            x4_written <= 1'b0;
        end else if (dut.u_core.reg_we && dut.u_core.rd_addr == 5'd4) begin
            x4 <= dut.u_core.rd_wdata;
            x4_written <= 1'b1;
        end
    end
`endif

    initial begin
        if ($test$plusargs("vcd")) begin
            $dumpfile("docs/evidence/waveforms/firmware_official.vcd");
            $dumpvars(1, tb_firmware_official);
            $dumpvars(1, dut.u_core);
        end
    end

    initial begin
        logic [31:0] last_fetch;
        int cycles, fetches;
        logic stuck, saw_illegal;
        rst = 1; repeat (2) @(negedge clk); rst = 0;
        last_fetch = 32'hFFFF_FFFF; cycles = 0; fetches = 0; stuck = 0; saw_illegal = 0;

        while (!stuck && cycles < 20000) begin
            @(negedge clk);
            cycles = cycles + 1;
            if (state == 4'd0) begin            // S_FETCH: um PC por instrucao
                stuck = (pc == last_fetch);
                last_fetch = pc;
                fetches = fetches + 1;
            end
            // illegal_o e combinacional do IR; so vale fora do FETCH/reset
            if (illegal === 1'b1 && state != 4'd0) saw_illegal = 1;
        end

        $display("[INFO] fim em pc=%h apos %0d ciclos / %0d buscas", pc, cycles, fetches);
        `CHECK_TRUE("firmware chegou ao laco final (j .)", stuck);
        `CHECK_TRUE("nenhuma instrucao ilegal executada", !saw_illegal);
        `CHECK_TRUE("laco final e o de PASS (0x004003EC), nao o de _error", pc == PASS_PC);
`ifndef GATE_LEVEL
        $display("[INFO] x4=%h (escrito=%0d)", x4, x4_written);
        `CHECK_TRUE("x4 escrito pelo firmware e igual a 0x00000000", x4_written && x4 == 32'd0);
`else
        $display("[INFO] netlist: x4 nao e observavel; PASS pelo laco de all_good (li x4, 0)");
`endif
        // _rvbl2_mem_transfer_test: copia .rodata (IMEM) -> .bss (DMEM 0x10010010)
        `CHECK_TRUE("dest_data = 11111111/22222222/33333333",
                       dut.u_dmem.mem[4] == 32'h1111_1111 && dut.u_dmem.mem[5] == 32'h2222_2222 &&
                       dut.u_dmem.mem[6] == 32'h3333_3333);
        `CHECK_TRUE("test_ram[0] = 12345678 (SW)", dut.u_dmem.mem[0] == 32'h1234_5678);

        $dumpflush;
        if (errors == 0) $display("=== tb_firmware_official: PASS ===");
        else begin
            $display("=== tb_firmware_official: FAIL (%0d erros) ===", errors);
            $fatal(1);
        end
        $finish;
    end
endmodule
