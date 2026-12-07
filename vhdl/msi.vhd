library ieee;
use ieee.std_logic_1164.all;

package msi is
  subtype nibble is std_logic_vector(3 downto 0);
  subtype segments is std_logic_vector(6 downto 0); -- abcdefg
  function gray_bin(g : std_logic_vector(2 downto 0)) return std_logic_vector;
  function bcd_segments(d : nibble) return segments;
end package;

package body msi is
  function gray_bin(g : std_logic_vector(2 downto 0)) return std_logic_vector is
    variable b : std_logic_vector(2 downto 0);
  begin
    b(2) := g(2);
    b(1) := b(2) xor g(1);
    b(0) := b(1) xor g(0);
    return b;
  end function;

  function bcd_segments(d : nibble) return segments is
  begin
    case d is
      when "0000" => return "1111110";
      when "0001" => return "0110000";
      when "0010" => return "1101101";
      when "0011" => return "1111001";
      when "0100" => return "0110011";
      when "0101" => return "1011011";
      when "0110" => return "0011111"; -- CD4511B: segmento a apagado
      when "0111" => return "1110000";
      when "1000" => return "1111111";
      when "1001" => return "1110011"; -- CD4511B: segmento d apagado
      when others => return "0000000";
    end case;
  end function;
end package body;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.msi.all;

entity hc283 is
  port (a, b : in nibble; ci : in std_logic; s : out nibble; co : out std_logic);
end entity;
architecture rtl of hc283 is
  signal total : unsigned(4 downto 0);
begin
  total <= ('0' & unsigned(a)) + ('0' & unsigned(b)) + unsigned'("0000" & ci);
  s <= std_logic_vector(total(3 downto 0));
  co <= total(4);
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.msi.all;

entity hc85 is
  port (a,b : in nibble; gt_i, eq_i, lt_i : in std_logic; gt_o, eq_o, lt_o : out std_logic);
end entity;
architecture rtl of hc85 is
begin
  process(all)
  begin
    if is_x(a & b) then
      gt_o <= 'X'; eq_o <= 'X'; lt_o <= 'X';
    elsif unsigned(a) > unsigned(b) then
      gt_o <= '1'; eq_o <= '0'; lt_o <= '0';
    elsif unsigned(a) < unsigned(b) then
      gt_o <= '0'; eq_o <= '0'; lt_o <= '1';
    elsif eq_i = '1' then
      gt_o <= '0'; eq_o <= '1'; lt_o <= '0';
    else
      gt_o <= not lt_i; eq_o <= '0'; lt_o <= not gt_i;
    end if;
  end process;
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity hc148 is
  port (i_n : in std_logic_vector(7 downto 0); ei_n : in std_logic;
        code_n : out std_logic_vector(2 downto 0); gs_n, eo_n : out std_logic);
end entity;
architecture rtl of hc148 is
begin
  process(all)
  begin
    code_n <= "111";
    gs_n <= '1';
    eo_n <= '1';
    if ei_n = '0' then
      eo_n <= '0';
      for k in 7 downto 0 loop
        if i_n(k) = '0' then
          code_n <= not std_logic_vector(to_unsigned(k, 3));
          gs_n <= '0';
          eo_n <= '1';
          exit;
        end if;
      end loop;
    end if;
  end process;
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use work.msi.all;

entity hc157 is
  port (a,b : in nibble; sel,g_n : in std_logic; y : out nibble);
end entity;
architecture rtl of hc157 is
begin
  y <= "0000" when g_n = '1' else a when sel = '0' else b;
end architecture;

library ieee;
use ieee.std_logic_1164.all;
use work.msi.all;

entity hc173 is
  port (d : in nibble; cp,mr,e1_n,e2_n,oe1_n,oe2_n : in std_logic;
        q : out nibble);
end entity;
architecture rtl of hc173 is
  signal stored : nibble;
begin
  process(cp, mr)
  begin
    if mr = '1' then
      stored <= "0000";
    elsif rising_edge(cp) then
      if (e1_n or e2_n) = '0' then
        stored <= d;
      end if;
    end if;
  end process;
  q <= stored when (oe1_n or oe2_n) = '0' else (others => 'Z');
end architecture;

library ieee;
use ieee.std_logic_1164.all;

entity hct595_pair is
  port (d,sclk,load,clear_n : in std_logic; parallel : out std_logic_vector(15 downto 0));
end entity;
architecture rtl of hct595_pair is
  signal shift : std_logic_vector(15 downto 0);
begin
  process(sclk, clear_n)
  begin
    if clear_n = '0' then
      shift <= (others => '0');
    elsif rising_edge(sclk) then
      shift <= shift(14 downto 0) & d;
    end if;
  end process;

  process(load)
  begin
    if rising_edge(load) then
      parallel <= shift;
    end if;
  end process;
end architecture;
