library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;
use work.msi.all;

entity tb_blocos is end entity;
architecture test of tb_blocos is
  signal a,b,total,sat,mux,panel_sel,u,d,q : nibble := (others => '0');
  signal ci,co,carry,passed,sel,stop_mux,show,ten,gt,eq,lt : std_logic := '0';
  signal gt_i,eq_i,lt_i : std_logic := '0';
  signal req_n : std_logic_vector(7 downto 0) := (others => '1');
  signal code_n,reason_n : std_logic_vector(2 downto 0);
  signal ei_n,gs_n,eo_n,gs2_n,eo2_n : std_logic := '1';
  signal f,live,closed,fire_n,rex_n,lock_n,unlocked,alarm : std_logic := '0';
  signal cp,mr,e1,e2,oe1,oe2 : std_logic := '0';
  signal seg : segments;

  function logic(condition : boolean) return std_logic is
  begin
    if condition then return '1'; end if;
    return '0';
  end;
  function n4(i : natural) return nibble is
  begin return std_logic_vector(to_unsigned(i,4)); end;

  type font is array(0 to 9) of natural;
  constant digits : font := (126,48,109,121,51,91,31,112,127,115);
begin
  adder : entity work.hc283 port map(a,b,ci,total,co);
  arithmetic : entity work.score_path port map(a,b,sat,carry,passed);
  comparator : entity work.hc85 port map(a,b,gt_i,eq_i,lt_i,gt,eq,lt);
  multiplexer : entity work.hc157 port map(a,b,sel,stop_mux,mux);
  enc : entity work.hc148 port map(req_n,ei_n,code_n,gs_n,eo_n);
  dec : entity work.decisao port map(f,live,closed,fire_n,rex_n,lock_n,
                                    reason_n,gs2_n,eo2_n,unlocked,alarm);
  display : entity work.painel port map(a,b,sel,show,panel_sel,u,ten,seg);
  reg173 : entity work.hc173 port map(d,cp,mr,e1,e2,oe1,oe2,q);

  process
    variable count,total_ref,limit,picked,winner : integer := 0;
    variable flags : std_logic_vector(5 downto 0);
    variable expected : natural;
  begin
    for x in 0 to 7 loop
      assert gray_bin(std_logic_vector(to_unsigned(x,3) xor (to_unsigned(x,3) srl 1))) =
             std_logic_vector(to_unsigned(x,3)) report "gray" severity failure;
      count := count+1;
    end loop;

    for x in 0 to 15 loop
      for y in 0 to 15 loop
        a <= n4(x); b <= n4(y);
        for c in 0 to 1 loop
          ci <= logic(c=1);
          wait for 10 ns;
          total_ref := x+y+c;
          assert co=logic(total_ref>15) and total=n4(total_ref mod 16) report "adder" severity failure;
          count := count+1;
        end loop;
        limit := minimum(x+y,15);
        assert sat=n4(limit) and carry=logic(x+y>15) and passed=logic(limit>=10)
          report "saturation/threshold" severity failure;
        count := count+1;
        for cascade in 0 to 7 loop
          gt_i <= logic(cascade mod 2=1);
          eq_i <= logic((cascade/2) mod 2=1);
          lt_i <= logic(cascade>=4);
          wait for 10 ns;
          if x>y then
            assert gt='1' and eq='0' and lt='0' report "comparator GT" severity failure;
          elsif x<y then
            assert gt='0' and eq='0' and lt='1' report "comparator LT" severity failure;
          else
            case cascade is
              when 0 => assert std_logic_vector'(gt & eq & lt)="101" report "comparator cascade undefined input 000" severity failure;
              when 1 => assert std_logic_vector'(gt & eq & lt)="100" report "comparator cascade GT" severity failure;
              when 4 => assert std_logic_vector'(gt & eq & lt)="001" report "comparator cascade LT" severity failure;
              when 5 => assert std_logic_vector'(gt & eq & lt)="000" report "comparator cascade undefined input 101" severity failure;
              when others => assert std_logic_vector'(gt & eq & lt)="010" report "comparator cascade EQ" severity failure;
            end case;
          end if;
          count := count+1;
        end loop;
        for modes in 0 to 3 loop
          sel <= logic(modes mod 2=1);
          stop_mux <= logic(modes>=2);
          show <= logic(modes<2);
          wait for 10 ns;
          if modes mod 2=0 then picked := x; else picked := y; end if;
          if modes<2 then
            assert mux=n4(picked) and seg=std_logic_vector(to_unsigned(digits(picked mod 10),7)) and
                   ten=logic(picked>=10) report "mux/display" severity failure;
          else
            assert mux="0000" and seg="0000000" and ten='0' report "display blank" severity failure;
          end if;
          assert u=n4(picked mod 10) and panel_sel=n4(picked) report "decimal" severity failure;
          count := count+1;
        end loop;
      end loop;
    end loop;

    for enabled in 0 to 1 loop
      for mask in 0 to 255 loop
        req_n <= not std_logic_vector(to_unsigned(mask,8));
        ei_n <= logic(enabled=0);
        wait for 10 ns;
        winner := -1;
        for i in 0 to 7 loop
          if (mask/(2**i)) mod 2=1 then winner := i; end if;
        end loop;
        expected := 7;
        if winner>=0 and enabled=1 then expected := 7-winner; end if;
        assert code_n=std_logic_vector(to_unsigned(expected,3))
          and gs_n=logic(winner<0 or enabled=0) and eo_n=logic(winner>=0 or enabled=0)
          report "priority 148" severity failure;
        count := count+1;
      end loop;
    end loop;

    for i in 0 to 63 loop
      flags := std_logic_vector(to_unsigned(i,6));
      f <= flags(0); live <= flags(1); closed <= flags(2);
      fire_n <= not flags(3); rex_n <= not flags(4); lock_n <= not flags(5);
      wait for 10 ns;
      winner := -1;
      if flags(3)='1' then winner := 7;
      elsif flags(4)='1' then winner := 6;
      elsif flags(5)='1' then winner := 5;
      elsif flags(2 downto 0)="111" then winner := 4;
      end if;
      expected := 7;
      if winner>=0 then expected := 7-winner; end if;
      assert reason_n=std_logic_vector(to_unsigned(expected,3)) and gs2_n=logic(winner<0)
         and eo2_n=logic(winner>=0) and unlocked=logic(winner=7 or winner=6 or winner=4)
         and alarm=logic(flags(0)='1' and flags(1)='0' and winner<6)
        report "decision/overlap" severity failure;
      count := count+1;
    end loop;

    for enables in 0 to 3 loop
      for outputs in 0 to 3 loop
        for datum in 0 to 15 loop
          e1 <= logic(enables mod 2=1); e2 <= logic(enables>=2);
          oe1 <= logic(outputs mod 2=1); oe2 <= logic(outputs>=2);
          mr <= '1'; cp <= '0'; d <= n4(datum);
          wait for 10 ns;
          mr <= '0';
          wait for 10 ns;
          cp <= '1';
          wait for 10 ns;
          if outputs>0 then
            assert q="ZZZZ" report "tristate" severity failure;
          elsif enables=0 then
            assert q=n4(datum) report "register capture" severity failure;
          else
            assert q="0000" report "register hold" severity failure;
          end if;
          count := count+1;
          e1 <= '0'; e2 <= '0'; oe1 <= '0'; oe2 <= '0';
          d <= n4(15-datum);
          wait for 10 ns;
          if enables=0 then
            assert q=n4(datum) report "output enable must preserve stored data" severity failure;
          else
            assert q="0000" report "enable changed with clock high" severity failure;
          end if;
          count := count+1;
        end loop;
      end loop;
    end loop;
    report "CASOS_BLOCOS=" & integer'image(count);
    finish;
  end process;
end architecture;
