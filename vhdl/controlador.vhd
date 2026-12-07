library ieee;
use ieee.std_logic_1164.all;
use work.msi.all;

entity score_path is
  port (raw,lux : in nibble; sat : out nibble; carry,passed : out std_logic);
end entity;
architecture structural of score_path is
  signal total,limited : nibble;
  signal co,lt : std_logic;
begin
  somador : entity work.hc283 port map(raw,lux,'0',total,co);
  saturadores : for k in 0 to 3 generate
    limited(k) <= total(k) or co;
  end generate;
  comparador : entity work.hc85 port map(limited,"1010",'0','1','0',open,open,lt);
  sat <= limited;
  carry <= co;
  passed <= not lt;
end architecture;

library ieee;
use ieee.std_logic_1164.all;

entity decisao is
  port (f,live,closed,fire_n,rex_n,lockdown_n : in std_logic;
        code_n : out std_logic_vector(2 downto 0);
        gs_n,eo_n,unlock,alarm : out std_logic);
end entity;
architecture structural of decisao is
  signal req_n,facial_n,not_live,alarm_n : std_logic;
  signal code : std_logic_vector(2 downto 0);
begin
  req_n <= not (f and live and closed);
  prioridade : entity work.hc148 port map(
    fire_n & rex_n & lockdown_n & req_n & "1111", '0', code, gs_n, eo_n);
  -- O bit 1 ativo baixo seleciona apenas I7 e I6 nesta ligação.
  facial_n <= req_n or not lockdown_n;
  unlock <= code(1) nand facial_n;
  not_live <= live nand live;
  alarm_n <= not (f and not_live and code(1));
  alarm <= alarm_n nand alarm_n;
  code_n <= code;
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use work.msi.all;

entity painel is
  port (id,sat : in nibble; sel,show : in std_logic;
        selected,unidades : out nibble; tens : out std_logic; seg : out segments);
end entity;
architecture structural of painel is
  signal d,bcd : nibble;
  signal over_nine : std_logic;
begin
  mux : entity work.hc157 port map(id,sat,sel,'0',d);
  over_nine <= d(3) and (d(2) or d(1));
  ajuste : entity work.hc283 port map(d,'0' & over_nine & over_nine & '0','0',bcd,open);
  selected <= d;
  unidades <= bcd;
  tens <= over_nine and show;
  seg <= bcd_segments(bcd) when show = '1' else "0000000";
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity prazo is
  generic (ticks : positive := 100);
  port (clk,rst,tag : in std_logic; fresh : out std_logic);
end entity;
architecture rtl of prazo is
  signal sync1, sync2, previous : std_logic;
  signal remaining : natural range 0 to ticks;
begin
  process(clk,rst)
  begin
    if rst = '1' then
      sync1 <= '0'; sync2 <= '0'; previous <= '0'; remaining <= 0;
    elsif rising_edge(clk) then
      sync1 <= tag;
      sync2 <= sync1;
      previous <= sync2;
      if sync2 /= previous and not is_x(sync2) then
        remaining <= ticks;
      elsif remaining > 0 then
        remaining <= remaining - 1;
      end if;
    end if;
  end process;
  fresh <= '1' when remaining /= 0 else '0';
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use work.msi.all;

entity controlador is
  generic (ticks : positive := 100);
  port (reset, clk_10ms, data,sclk,load,cap,window : in std_logic;
        gray : in std_logic_vector(2 downto 0);
        lux : in std_logic_vector(1 downto 0);
        live,fire_n,rex_n,lockdown_n,bus_off,disp_sel : in std_logic;
        id_bus : out nibble; angle,code_n : out std_logic_vector(2 downto 0);
        sat,selected,unidades : out nibble; seg : out segments;
        closed,present,fresh,valid_sample,gs_n,eo_n,tens,unlock,alarm,coil : out std_logic);
end entity;
architecture structural of controlador is
  signal frame : std_logic_vector(15 downto 0);
  signal id_q,id,score : nibble;
  signal bin : std_logic_vector(2 downto 0);
  signal active,has_frame,show,id_ok,score_ok,f,unlock_i : std_logic;
begin
  entrada : entity work.hct595_pair port map(data,sclk,load,not reset,frame);
  registro : entity work.hc173 port map(frame(3 downto 0),cap,reset,'0','0',bus_off,reset,id_q);
  id_bus <= id_q;
  -- Equivalente digital aos pull-downs do barramento.
  polarizacao : for k in 0 to 3 generate
    id(k) <= '0' when id_q(k) = 'Z' else id_q(k);
  end generate;
  temporizador : entity work.prazo generic map(ticks) port map(clk_10ms,reset,frame(11),fresh);
  bin <= gray_bin(gray);
  angle <= bin;
  closed <= not (bin(2) or bin(1) or bin(0));
  process(cap, reset)
  begin
    if reset = '1' then
      has_frame <= '0';
    elsif rising_edge(cap) then
      has_frame <= '1';
    end if;
  end process;
  active <= fresh and window and has_frame;
  present <= active and frame(9);
  show <= active and frame(10) and frame(9);
  valid_sample <= show;
  caminho : entity work.score_path port map(frame(7 downto 4),"00" & lux,score,open,score_ok);
  sat <= score;
  id_ok <= (id(3) or id(2) or id(1) or id(0)) and not (id(3) and (id(2) or id(1)));
  f <= show and id_ok and score_ok;
  nucleo : entity work.decisao port map(f,live,closed,fire_n,rex_n,lockdown_n,
                                      code_n,gs_n,eo_n,unlock_i,alarm);
  visores : entity work.painel port map(id,score,disp_sel,show,selected,unidades,tens,seg);
  unlock <= unlock_i;
  coil <= not (reset or unlock_i);
end architecture;
