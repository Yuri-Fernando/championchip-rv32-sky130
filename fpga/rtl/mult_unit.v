// FPGA implementation of the original combinational Zmmul interface.
// One signed 33x33 product; extension bits select signed/unsigned operands.
// Latency and ISA encodings are unchanged. rv32_defs.vh is supplied by exporter.
module mult_unit (
    input wire [31:0] a_i,
    input wire [31:0] b_i,
    input wire [3:0] mult_sel_i,
    output reg [31:0] result_o
);
    wire signed [32:0] a_ext, b_ext;
    wire signed [65:0] product;
    wire signed_a, signed_b;
    assign signed_a = (mult_sel_i == `MULT_MULH) || (mult_sel_i == `MULT_MULHSU);
    assign signed_b = (mult_sel_i == `MULT_MULH);
    assign a_ext = {signed_a && a_i[31], a_i};
    assign b_ext = {signed_b && b_i[31], b_i};
    assign product = a_ext * b_ext;

    always @* begin
        case (mult_sel_i)
            `MULT_MUL: result_o = product[31:0];
            `MULT_MULH, `MULT_MULHSU, `MULT_MULHU: result_o = product[63:32];
            default: result_o = 32'd0;
        endcase
    end
endmodule
