# HoloForge Lab

HoloForge Lab is a self-evolving innovation simulator written in Python.
It models an ecosystem of agents that combine concepts, launch experimental projects, and shift a synthetic market over time.

## Features
- Multi-agent simulation with evolving behavior
- Concept network with hybrid concept spawning
- Project scoring with risk, coherence, novelty, and trend
- Market pulse and volatility dynamics
- Interactive REPL commands and auto-run mode
- Save/load simulation state as JSON

## Requirements
- Python 3.10+

## Quick Start
```bash
python python.py
```

## Auto Mode
```bash
python python.py --auto 20 --top 5 --story
```

## Useful Commands (REPL)
- `help`
- `tick 5`
- `status`
- `top 5`
- `agents`
- `concepts 12`
- `map 10`
- `events 8`
- `story`
- `save lab_state.json`
- `load lab_state.json`

## Reproducible Runs
```bash
python python.py --seed 42 --auto 30 --top 10 --story
```

## Save State from Auto Mode
```bash
python python.py --auto 50 --save lab_state.json
```

## License
MIT (add your preferred license text if needed).
