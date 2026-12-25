`timescale 1ns/1ps

// Board boundary for the AD9361. The PS block design supplies SPI0 master
// signals, GPIO and the fabric domain. The clock network must derive the
// SERDES clocks from data_clk_buffered and qualify reset with clock lock.
module ad9361_board (
    input  logic       data_clk_p,
    input  logic       data_clk_n,
    input  logic       rx_frame_p,
    input  logic       rx_frame_n,
    input  logic [5:0] p0_d_p,
    input  logic [5:0] p0_d_n,
    output logic       fb_clk_p,
    output logic       fb_clk_n,
    output logic       tx_frame_p,
    output logic       tx_frame_n,
    output logic [5:0] p0_tx_p,
    output logic [5:0] p0_tx_n,

    output logic ad_spi_clk,
    output logic ad_spi_enb,
    output logic ad_spi_di,
    input  logic ad_spi_do,
    output logic ad_resetb,
    output logic ad_enable,
    output logic ad_txnrx,
    output logic ad_en_agc,

    input  logic spi0_sclk,
    input  logic spi0_ss0_n,
    input  logic spi0_mosi,
    output logic spi0_miso,
    input  logic gpio_reset_n,
    input  logic gpio_enable,
    input  logic gpio_txnrx,
    input  logic gpio_en_agc,

    input  logic        fabric_clk,
    input  logic        fabric_rst_n,
    output logic        data_clk_buffered,
    input  logic        iserdes_clk,
    input  logic        iserdes_clk_div,
    output logic [31:0] m_axis_rx_tdata,
    output logic        m_axis_rx_tvalid,
    input  logic        m_axis_rx_tready,
    input  logic [31:0] s_axis_tx_tdata,
    input  logic        s_axis_tx_tvalid,
    output logic        s_axis_tx_tready
);
    assign ad_spi_clk = spi0_sclk;
    assign ad_spi_enb = spi0_ss0_n;
    assign ad_spi_di  = spi0_mosi;
    assign spi0_miso  = ad_spi_do;
    assign ad_resetb  = gpio_reset_n;
    assign ad_enable  = gpio_enable;
    assign ad_txnrx   = gpio_txnrx;
    assign ad_en_agc  = gpio_en_agc;

    ad9361_if interface_i (
        .fabric_clk, .fabric_rst_n,
        .data_clk_p, .data_clk_n, .data_clk_buffered,
        .rx_frame_p, .rx_frame_n, .p0_d_p, .p0_d_n,
        .fb_clk_p, .fb_clk_n, .tx_frame_p, .tx_frame_n, .p0_tx_p, .p0_tx_n,
        .iserdes_clk, .iserdes_clk_div,
        .m_axis_rx_tdata, .m_axis_rx_tvalid, .m_axis_rx_tready,
        .s_axis_tx_tdata, .s_axis_tx_tvalid, .s_axis_tx_tready
    );
endmodule
