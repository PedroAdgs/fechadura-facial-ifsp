set terminal pdfcairo color enhanced font "DejaVu Sans,10" size 10.5in,7.2in
set output "build/pcb/ondas.pdf"
d="build/pcb/spice/"
set key top center outside horizontal
set grid ytics back lc rgb "#d0d8dd"
set border 3
set tics nomirror
set style line 1 lc rgb "#127477" lw 2
set style line 2 lc rgb "#2672b6" lw 2
set style line 3 lc rgb "#a14332" lw 2
set style line 4 lc rgb "#544b9d" lw 2

set multiplot layout 2,2 rowsfirst title "Ensaios elétricos da PCB 1.0 | ngspice 47 | condições nominais"
set title "Recepção e filtro de captura"
set xlabel "Tempo (µs)"
set ylabel "Tensão (V)"
set xrange [0:145]
set yrange [-.1:3.8]
plot d."interface_nominal.dat" using ($1*1e6):2 with lines ls 2 title "SCLK", \
     "" using ($1*1e6):3 with lines ls 1 title "LOAD", \
     "" using ($1*1e6):4 with lines ls 3 title "CAP RC"

set title "Comando e contato NC"
set xlabel "Tempo (ms)"
set ylabel "VDS, VGS (V)"
set y2label "Corrente (A)"
set y2tics 0.2
set xrange [0:165]
set yrange [-.5:16]
set y2range [-.02:.6]
plot d."potencia_nominal.dat" using ($1*1000):2 with lines ls 2 title "VDS", \
     "" using ($1*1000):4 with lines ls 4 title "VGS", \
     "" using ($1*1000):3 axes x1y2 with lines ls 3 title "Bobina"
unset y2tics
unset y2label

set title "Prazo, transições de TAG e queda da alimentação"
set xlabel "Tempo (s)"
set ylabel "Tensão (V)"
set xrange [0:3.3]
set yrange [-.1:5.5]
plot d."watchdog_nominal.dat" using 1:2 with lines ls 1 title "FRESH", \
     "" using 1:3 with lines ls 4 title "RC 1", \
     "" using 1:4 with lines ls 2 title "RC 2"

set title "Alimentação e rearme após subtensão"
set xlabel "Tempo (s)"
set xrange [0:1.65]
plot d."alimentacao_nominal.dat" using 1:2 with lines ls 2 title "Lógica", \
     "" using 1:3 with lines ls 3 title "Câmera", \
     "" using 1:4 with lines ls 1 title "RESET OK"
unset multiplot

set multiplot layout 2,1 rowsfirst title "Ensaio misto do conector J1 ao eletroímã | ngspice 47"
set title "Prioridade, alerta de bancada e expiração"
set xlabel "Tempo (s)"
set xrange [0:2.06]
set ylabel "Níveis lógicos"
set yrange [-.2:5.2]
set ytics ("FRESH" 0,"ACTIVE" 1.15,"ALARME" 2.3,"DESTRAVA" 3.45)
plot d."integrada.dat" using 1:($5/5) with steps ls 2 title "FRESH", \
     "" using 1:($4/5+1.15) with steps ls 1 title "ACTIVE", \
     "" using 1:($3/5+2.3) with steps ls 3 title "ALARME", \
     "" using 1:($2/5+3.45) with steps ls 4 title "DESTRAVA"

set title "Captura útil e queda de corrente na abertura"
set xlabel "Tempo (s)"
set ylabel "Valor digital"
set xrange [.18:.81]
set yrange [-1:17]
set ytics auto
set y2range [-.02:.55]
set y2tics .15
set y2label "Corrente (A)"
plot d."integrada.dat" using 1:9 with steps ls 4 title "ID", \
     "" using 1:10 with steps ls 2 title "Score saturado", \
     "" using 1:8 axes x1y2 with lines ls 3 title "Bobina"
unset multiplot
unset output
