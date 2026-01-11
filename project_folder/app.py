from flask import Flask, render_template, request, jsonify
import itertools

app = Flask(__name__)

def get_input_ports(gate_id, circuit_structure):
    if gate_id not in circuit_structure: return []
    g_type = circuit_structure[gate_id]['type']
    if g_type in ['AND', 'OR']: return [f"{gate_id}-input1", f"{gate_id}-input2"]
    if g_type in ['NOT', 'OUTPUT']: return [f"{gate_id}-input1"]
    return []

def resolve_input_connection(input_port_id, connections):
    for conn in connections:
        if conn['to'] == input_port_id: return conn['from']
    return None

def evaluate_gate_output(gate_id, circuit_structure, connections, input_values, cache, visited):
    if gate_id not in circuit_structure: return 0
    if gate_id in visited: raise RecursionError("Cycle detected")
    if gate_id in cache: return cache[gate_id]

    gate = circuit_structure[gate_id]
    if gate['type'] == 'INPUT':
        result = input_values.get(gate['label'], 0)
    else:
        visited.add(gate_id)
        input_ports = get_input_ports(gate_id, circuit_structure)
        vals = []
        for p_id in input_ports:
            src_p_id = resolve_input_connection(p_id, connections)
            if src_p_id:
                src_g_id = src_p_id.split('-')[0]
                vals.append(evaluate_gate_output(src_g_id, circuit_structure, connections, input_values, cache, visited))
            else:
                vals.append(0)
        visited.remove(gate_id)

        t = gate['type']
        if t == 'NOT': result = 1 - vals[0] if vals else 1
        elif t == 'AND': result = 1 if len(vals) >= 2 and all(vals) else 0
        elif t == 'OR': result = 1 if any(vals) else 0
        elif t == 'OUTPUT': result = vals[0] if vals else 0
        else: result = 0

    cache[gate_id] = result
    return result

@app.route('/')
def index(): return render_template('builder_test.html')

@app.route('/calculate_interactive', methods=['POST'])
def calculate_interactive():
    data = request.json
    struct, conn, state = data['circuit_structure'], data['connections'], data['input_state']
    outs = {id: g for id, g in struct.items() if g['type'] == 'OUTPUT'}
    res = {}
    try:
        cache = {}
        for o_id, g in outs.items():
            res[g['label']] = evaluate_gate_output(o_id, struct, conn, state, cache, set())
        return jsonify({'input_values': state, 'output_values': res})
    except Exception as e: return jsonify({'error': str(e)})

@app.route('/calculate_truth_table', methods=['POST'])
def calculate_truth_table():
    data = request.json
    struct, conn = data['circuit_structure'], data['connections']
    in_gates = {id: g for id, g in struct.items() if g['type'] == 'INPUT'}
    out_gates = {id: g for id, g in struct.items() if g['type'] == 'OUTPUT'}
    
    if not in_gates or not out_gates: return jsonify({'error': 'Нужны входы и выходы'})

    in_labels = sorted(list(set(g['label'] for g in in_gates.values())))
    out_labels = sorted(list(set(g['label'] for g in out_gates.values())))
    
    table = []
    for combo in itertools.product([0, 1], repeat=len(in_labels)):
        input_map = dict(zip(in_labels, combo))
        cache = {}
        row = list(combo)
        for label in out_labels:
            o_id = next(id for id, g in out_gates.items() if g['label'] == label)
            row.append(evaluate_gate_output(o_id, struct, conn, input_map, cache, set()))
        table.append(row)
    return jsonify({'headers': in_labels + out_labels, 'table': table})

if __name__ == '__main__':
    app.run(debug=True, port=7865)