set terminal pdfcairo enhanced color font "DejaVu Sans,10" size 8.0in,3.4in
set output "build/onda-captura.pdf"
set title "Captura série e transferência coerente (GHDL)"
set xlabel "Tempo de simulação (µs)"
set xrange [0:66]
set yrange [-0.25:11]
set ytics ("SCLK" 0,"LOAD" 2,"CAP" 4,"WINDOW" 6,"Amostra válida" 8,"Reset" 10)
set grid ytics
unset key
plot for [i=0:4] "build/onda.dat" using 1:(column(int(word("2 3 4 5 8",i+1)))*0.7+2*i) with steps lw 1.4,      "build/onda.dat" using 1:($16*0.7+10) with steps lw 1.4
set output "build/onda-expiracao.pdf"
set title "Expiração e retomada após transição de TAG (GHDL)"
set xrange [1255:1600]
set yrange [-0.25:9]
set ytics ("Bobina" 0,"Destrava" 2,"FRESH" 4,"WINDOW" 6,"Reset" 8)
plot for [i=0:4] "build/onda.dat" using 1:(column(int(word("11 10 9 5 16",i+1)))*0.7+2*i) with steps lw 1.4
set output "build/onda-potencia.pdf"
set title "Liberação eletrônica e corte físico (modelo ngspice)"
set xlabel "Tempo (ms)"
set xrange [52:166]
set yrange [-1:15]
set y2range [-0.08:0.48]
set ytics auto nomirror
set y2tics 0.1
set ylabel "Tensão no dreno (V)"
set y2label "Corrente da bobina (A)"
set grid xtics ytics
set key bottom left
plot "build/potencia.dat" using ($1*1000):2 with lines lw 1.5 title "Dreno",      "build/potencia.dat" using ($1*1000):4 axes x1y2 with lines lw 1.5 title "Corrente"
