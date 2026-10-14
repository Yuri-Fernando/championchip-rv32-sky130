// =============================================================================
// tb_address_decoder.sv - Decodificador com a interface da Figura 4 do Block
// Guide: inicio/fim dos ranges IMEM/DMEM; fora de faixa; endereco sem os dois
// bits inferiores; we e bw so para a DMEM; oe para as duas; mux do dado lido.
// =============================================================================
`include "rv32_defs.vh"
`include "tb_utils.vh"

module tb_address_decoder;
    logic [31:0] address;
    logic         we, oe;
    logic [3:0]  bw;
    logic [31:0] dmem_address, imem_address, data;
    logic         dmem_we, dmem_oe, imem_oe;
    logic [3:0]  dmem_bw;
    logic [31:0] imem_data = 32'hAAAA_0001, dmem_data = 32'hDDDD_0002;
    int errors = 0;

    address_decoder dut (
        .address_i(address), .we_i(we), .oe_i(oe), .bw_i(bw),
        .dmem_address_o(dmem_address), .dmem_we_o(dmem_we), .dmem_oe_o(dmem_oe),
        .dmem_bw_o(dmem_bw), .dmem_data_i(dmem_data),
        .imem_address_o(imem_address), .imem_oe_o(imem_oe), .imem_data_i(imem_data),
        .data_o(data)
    );

    initial begin
        oe = 1; we = 0; bw = 4'b1111;

        address = `IMEM_BASE; #1;
        `CHECK_TRUE("IMEM inicio: oe ativo", imem_oe && !dmem_oe);
        `CHECK_EQ("IMEM inicio: data_o = dado da IMEM", data, imem_data);

        address = `IMEM_END; #1;
        `CHECK_TRUE("IMEM fim: oe ativo", imem_oe);

        address = `IMEM_END + 32'd1; #1;
        `CHECK_TRUE("IMEM fim+1 fora de faixa: nenhum oe", !imem_oe && !dmem_oe);
        `CHECK_EQ("fora de faixa: data_o = 0", data, 32'd0);

        address = `DMEM_BASE; #1;
        `CHECK_TRUE("DMEM inicio: oe ativo", dmem_oe && !imem_oe);
        `CHECK_EQ("DMEM inicio: data_o = dado da DMEM", data, dmem_data);

        address = `DMEM_END; #1;
        `CHECK_TRUE("DMEM fim: oe ativo", dmem_oe);

        // Endereco segue para os dispositivos sem os dois bits inferiores
        address = `DMEM_BASE + 32'd6; #1;
        `CHECK_EQ("DMEM: endereco alinhado em 4 bytes", dmem_address, `DMEM_BASE + 32'd4);
        address = `IMEM_BASE + 32'd3; #1;
        `CHECK_EQ("IMEM: endereco alinhado em 4 bytes", imem_address, `IMEM_BASE);

        // IMEM nunca recebe escrita: o decodificador nem tem saida de we para ela
        address = `IMEM_BASE; we = 1; #1;
        `CHECK_TRUE("we na faixa da IMEM nao chega a DMEM", !dmem_we);
        `CHECK_EQ("bw nao chega a DMEM fora da faixa dela", dmem_bw, 4'b0000);

        // DMEM: we e bw propagados dentro da faixa
        address = `DMEM_BASE; we = 1; bw = 4'b0011; #1;
        `CHECK_TRUE("DMEM we ativo dentro da faixa", dmem_we);
        `CHECK_EQ("DMEM bw propagado", dmem_bw, 4'b0011);

        `TB_FINISH("tb_address_decoder");
    end
endmodule
