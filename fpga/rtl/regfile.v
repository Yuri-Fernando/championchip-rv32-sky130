// FPGA register bank: asynchronous reads, synchronous writes/reset, x0=0.
// Valid bits implement architectural reset without resetting the data RAM.
// This permits LUT RAM inference. Raw data cells retain old values on reset;
// both public read ports return zero until the corresponding word is written.
module regfile (
    input wire clk_i,
    input wire rst_i,
    input wire [4:0] rs1_addr_i,
    input wire [4:0] rs2_addr_i,
    input wire [4:0] rd_addr_i,
    input wire [31:0] rd_wdata_i,
    input wire rd_we_i,
    output wire [31:0] rs1_rdata_o,
    output wire [31:0] rs2_rdata_o
);
    reg [31:0] regs [0:31];
    reg [31:0] valid;
    integer i;
    initial begin
        for (i = 0; i < 32; i = i + 1) regs[i] = 32'd0;
        valid = 32'd0;
    end

    assign rs1_rdata_o = (rs1_addr_i != 0 && valid[rs1_addr_i]) ? regs[rs1_addr_i] : 32'd0;
    assign rs2_rdata_o = (rs2_addr_i != 0 && valid[rs2_addr_i]) ? regs[rs2_addr_i] : 32'd0;

    always @(posedge clk_i) begin
        if (rst_i) valid <= 32'd0;
        else if (rd_we_i && rd_addr_i != 0) valid[rd_addr_i] <= 1'b1;
        if (!rst_i && rd_we_i && rd_addr_i != 0) regs[rd_addr_i] <= rd_wdata_i;
    end
endmodule
