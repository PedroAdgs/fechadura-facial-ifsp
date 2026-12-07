library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
use work.msi.all;

entity tb_integracao is end entity;
architecture test of tb_integracao is
  signal reset, clk, data, sclk, load, cap, window : std_logic := '0';
  signal gray, angle, code_n : std_logic_vector(2 downto 0) := "000";
  signal lux : std_logic_vector(1 downto 0) := "00";
  signal live,bus_off,disp_sel : std_logic := '0';
  signal fire_n,rex_n,lock_n : std_logic := '1';
  signal id_bus,sat,selected,u : nibble;
  signal seg : segments;
  signal closed,present,fresh,valid,gs_n,eo_n,ten,unlock,alarm,coil : std_logic;
begin
  dut : entity work.controlador port map(reset,clk,data,sclk,load,cap,window,gray,lux,
      live,fire_n,rex_n,lock_n,bus_off,disp_sel,id_bus,angle,code_n,sat,selected,u,seg,
      closed,present,fresh,valid,gs_n,eo_n,ten,unlock,alarm,coil);
  process
    variable tag : natural := 0;
    variable count : natural := 0;
    procedure check(condition : boolean; description : string) is
    begin
      assert condition report description severity failure;
      count := count+1;
    end;
    procedure pulse(signal line : out std_logic) is
    begin
      line <= '1'; wait for 1 us;
      line <= '0'; wait for 1 us;
    end;
    procedure publish(id,score,flags : natural; flip : boolean := true) is
      variable record_word : unsigned(15 downto 0);
    begin
      if flip then tag := 1-tag; end if;
      record_word := to_unsigned(2048*tag+flags*512+score*16+id,16);
      window <= '0'; wait for 1 us;
      check(unlock='0' and valid='0' and seg="0000000","silence during transfer");
      for k in record_word'range loop
        data <= record_word(k); wait for 1 us;
        pulse(sclk);
      end loop;
      pulse(load);
      pulse(cap);
      window <= '1'; wait for 1 us;
      for k in 1 to 3 loop pulse(clk); end loop;
    end;
  begin
    reset <= '1';
    wait for 2 us;
    check(id_bus="ZZZZ" and coil='0' and fresh='0' and unlock='0',"power on reset");
    fire_n <= '0'; wait for 1 us;
    check(unlock='1' and coil='0' and code_n="000","fire during reset");
    fire_n <= '1'; reset <= '0'; wait for 1 us;
    check(coil='1' and valid='0',"armed before first frame");
    live <= '1';
    for id in 0 to 15 loop
      publish(id,10,3);
      check((unlock='1')=(id>=1 and id<=9),"ID range");
    end loop;
    publish(7,9,3);
    check(unlock='0' and sat="1001","low score");
    lux <= "01"; wait for 1 us;
    check(unlock='1' and sat="1010","threshold equality");
    publish(9,15,3);
    disp_sel <= '1'; lux <= "11"; wait for 1 us;
    check(unlock='1' and sat="1111" and ten='1' and u="0101","saturation and decimal 15");
    bus_off <= '1'; wait for 1 us;
    check(id_bus="ZZZZ" and unlock='0',"disabled bus cannot authorize");
    bus_off <= '0'; gray <= "100"; wait for 1 us;
    check(angle="111" and closed='0' and unlock='0',"angle prevents external authorization");
    gray <= "000"; lock_n <= '0'; wait for 1 us;
    check(unlock='0' and code_n="010","lockdown interrupts facial authorization");
    rex_n <= '0'; wait for 1 us;
    check(unlock='1' and code_n="001","REX overrides lockdown");
    fire_n <= '0'; wait for 1 us;
    check(unlock='1' and code_n="000","fire overrides REX");
    rex_n <= '1'; fire_n <= '1'; lock_n <= '1'; live <= '0'; wait for 1 us;
    check(alarm='1' and unlock='0',"no liveness");
    publish(0,0,1);
    check(present='1' and alarm='0' and valid='0',"detected without a candidate");
    publish(0,0,0);
    check(present='0' and unlock='0',"loss of capture");
    live <= '1';
    publish(4,12,3);
    for k in 1 to 99 loop pulse(clk); end loop;
    check(fresh='1' and unlock='1',"tick 99");
    pulse(clk);
    check(fresh='0' and unlock='0' and coil='1' and seg="0000000","fixed link expires");
    publish(4,12,3,false);
    check(fresh='0' and unlock='0',"replay with stale tag");
    publish(4,12,3);
    check(fresh='1' and unlock='1',"fresh transition recovers");
    window <= '0'; wait for 1 us;
    check(valid='0' and unlock='0',"link low before expiry");
    if tag=0 then publish(4,12,3); end if;
    reset <= '1'; wait for 1 us;
    check(coil='0' and fresh='0' and id_bus="ZZZZ","reset with stored frame");
    reset <= '0'; window <= '1';
    wait for 1 us;
    for k in 1 to 3 loop pulse(clk); end loop;
    check(fresh='1' and valid='0' and unlock='0' and coil='1',
          "retained tag cannot replace first capture");
    for k in 1 to 5 loop
      data <= '1'; wait for 1 us;
      pulse(sclk);
    end loop;
    check(valid='0' and unlock='0', "partial shift cannot publish");
    report "CASOS_INTEGRACAO=" & integer'image(count);
    finish;
  end process;
end architecture;
