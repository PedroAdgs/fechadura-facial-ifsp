import java.awt.Color;
import java.awt.image.BufferedImage;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;
import javax.imageio.ImageIO;

import com.cburch.logisim.Main;
import com.cburch.logisim.circuit.CircuitState;
import com.cburch.logisim.circuit.Analyze;
import com.cburch.logisim.circuit.Circuit;
import com.cburch.logisim.comp.ComponentDrawContext;
import com.cburch.logisim.data.Value;
import com.cburch.logisim.file.Loader;
import com.cburch.logisim.instance.Instance;
import com.cburch.logisim.instance.StdAttr;
import com.cburch.logisim.proj.Project;
import com.cburch.logisim.std.wiring.Pin;

/** Executa os casos no propagador do Logisim, mantendo estado entre as linhas. */
class SimulaLogisim {
    private final Circuit circuit;
    private final CircuitState state;
    private final Map<String, Instance> pins = new HashMap<>();

    SimulaLogisim(Project project, Circuit circuit) {
        this.circuit = circuit;
        state = CircuitState.createRootState(project, circuit, Thread.currentThread());
        Analyze.getPinLabels(circuit).forEach((pin, name) -> pins.put(name, pin));
        settle();
    }

    void inputs(String values) {
        if (values.isEmpty()) return;
        for (String field : values.split(",")) {
            var pair = field.split("=");
            var pin = pins.get(pair[0]);
            if (pin == null || !Pin.FACTORY.isInputPin(pin)) {
                throw new AssertionError("Entrada inválida " + field);
            }
            var width = pin.getAttributeValue(StdAttr.WIDTH);
            var value = Value.createKnown(width, Long.parseLong(pair[1]));
            Pin.FACTORY.driveInputPin(state.getInstanceState(pin), value);
            state.markComponentAsDirty(pin.getComponent());
        }
    }

    void settle() {
        var propagator = state.getPropagator();
        propagator.propagate();
        if (propagator.isOscillating()) throw new AssertionError("Oscilação em " + circuit.getName());
    }

    void verify(String values, long line) {
        if (values.isEmpty()) return;
        for (String field : values.split(",")) {
            var pair = field.split("=");
            var pin = pins.get(pair[0]);
            if (pin == null || Pin.FACTORY.isInputPin(pin)) {
                throw new AssertionError("Saída inválida " + field);
            }
            var actual = Pin.FACTORY.getValue(state.getInstanceState(pin));
            var wanted = pair[1].equals("U")
                ? Value.createUnknown(pin.getAttributeValue(StdAttr.WIDTH))
                : Value.createKnown(pin.getAttributeValue(StdAttr.WIDTH), Long.parseLong(pair[1]));
            if (!actual.equals(wanted)) {
                throw new AssertionError("Linha " + line + " " + circuit.getName() + " "
                        + pair[0] + " esperado " + wanted + " obtido " + actual);
            }
        }
    }

    void export(Path file) throws Exception {
        var scratch = new BufferedImage(1, 1, BufferedImage.TYPE_INT_RGB);
        var metrics = scratch.createGraphics();
        var bounds = circuit.getBounds(metrics);
        metrics.dispose();
        final int pad = 25;
        final double scale = 1.5;
        var rendered = new BufferedImage((int) (scale*(bounds.getWidth()+2*pad)),
                                        (int) (scale*(bounds.getHeight()+2*pad)),
                                        BufferedImage.TYPE_INT_RGB);
        var graphics = rendered.createGraphics();
        graphics.setColor(Color.WHITE);
        graphics.fillRect(0,0,rendered.getWidth(),rendered.getHeight());
        graphics.setColor(Color.BLACK);
        graphics.scale(scale,scale);
        graphics.translate(pad-bounds.getX(), pad-bounds.getY());
        var context = new ComponentDrawContext(null, circuit, state, graphics, graphics, false);
        circuit.draw(context, java.util.List.of());
        graphics.dispose();
        ImageIO.write(rendered,"PNG",file.toFile());
    }

    void demoPanel() {
        inputs("RESET=1,TICK=0,INCENDIO_N=1,REX_N=1,LOCKDOWN_N=1");
        settle();
        inputs("RESET=0,INJETAR=1,QUADRO=3833,VIDA=1,DISP_SEL=1,LUX2=3");
        settle();
        inputs("LOAD=1"); settle();
        inputs("CAP=1"); settle();
        inputs("LOAD=0,CAP=0,WINDOW=1"); settle();
        for (int tick=0; tick<3; tick++) {
            inputs("TICK=1"); settle();
            inputs("TICK=0"); settle();
        }
    }

    public static void main(String[] args) {
        int result = 1;
        try {
            Main.headless = true;
            var loader = new Loader(null) {
                @Override public void showError(String error) { throw new IllegalArgumentException(error); }
            };
            var file = loader.openLogisimFile(new File(args[0]), Map.of());
            var project = new Project(file);
            try {
                var simulations = new HashMap<String, SimulaLogisim>();
                var counts = new TreeMap<String, Integer>();
                long line = 0;
                for (String row : Files.readAllLines(Path.of(args[1]))) {
                    line++;
                    var fields = row.split("\t",-1);
                    var simulation = simulations.computeIfAbsent(fields[0],
                            name -> new SimulaLogisim(project, file.getCircuit(name)));
                    simulation.inputs(fields[1]);
                    simulation.settle();
                    simulation.verify(fields[2], line);
                    if (!fields[2].isEmpty()) counts.merge(fields[0], 1, Integer::sum);
                }
                counts.forEach((c,n) -> System.out.println(c + "=" + n));
                System.out.println("CASOS_LOGISIM=" + counts.values().stream().mapToInt(i->i).sum());
                if (args.length > 2) {
                    var output = Path.of(args[2]);
                    Files.createDirectories(output);
                    for (String name : new String[]{"Painel_de_bancada","Soma_e_limiar","Nucleo_NAND",
                                                     "Registro_HC173","Diagnostico"}) {
                        var circuit = new SimulaLogisim(project,file.getCircuit(name));
                        if (name.equals("Painel_de_bancada")) circuit.demoPanel();
                        circuit.export(output.resolve(name + ".png"));
                    }
                }
                result = 0;
            } finally {
                project.getSimulator().shutDown();
            }
        } catch (Throwable error) {
            error.printStackTrace(System.err);
        }
        System.exit(result);
    }
}
