`timescale 1ns/1ps

// Paste this complete file into ChipInventor's Testbench - Beta Version tab.
// Keep the standalone FPGA V3 circuit in design/hdl.v.
module testbench;
    reg clk_i;
    reg rst_i;
    wire [3:0] led_o;
    wire [31:0] pc, signature, blocks, cpu_cycles;
    wire done, pass, fail, illegal;
    integer elapsed_cycles;
    integer vcd_file;

    top dut (.clk_i(clk_i), .rst_i(rst_i), .led_o(led_o));
    assign pc = dut.pc_dbg_o;
    assign signature = dut.result_sig_o;
    assign blocks = dut.result_blocks_o;
    assign cpu_cycles = dut.cycles_o;
    assign done = dut.done_o;
    assign pass = dut.pass_o;
    assign fail = dut.fail_o;
    assign illegal = dut.illegal_o;

    initial clk_i = 1'b0;
    always #5 clk_i = ~clk_i;

    initial begin
        // Some hosted simulators do not allow files in the working directory.
        // Waveform capture is optional; the functional checks must still run.
        vcd_file = $fopen("testbench.vcd", "w");
        if (vcd_file != 0) begin
            $fclose(vcd_file);
            $dumpfile("testbench.vcd");
            // Only diagnostic signals, not the entire memory hierarchy.
            $dumpvars(1, testbench);
        end else begin
            $display("VCD unavailable: continuing with console verification.");
        end
    end

    initial begin
        rst_i = 1'b1;
        elapsed_cycles = 0;
        repeat (2) @(negedge clk_i);
        rst_i = 1'b0;

        while (elapsed_cycles < 5000 && done !== 1'b1) begin
            @(negedge clk_i);
            elapsed_cycles = elapsed_cycles + 1;
        end
        #1;
        $display("cycles=%0d pc=%h signature=%h blocks=%0d led=%b",
                 cpu_cycles, pc, signature, blocks, led_o);
        if (done === 1'b1 && pass === 1'b1 && fail === 1'b0 &&
            illegal === 1'b0 && signature === 32'h600dc0de &&
            blocks === 32'd9 && cpu_cycles === 32'd349 &&
            pc === 32'h0040018c && led_o === 4'b0011)
            $display("=== ChampionCHIP TESTBENCH: PASS ===");
        else
            $display("=== ChampionCHIP TESTBENCH: FAIL ===");
        #20;
        $finish;
    end
endmodule
