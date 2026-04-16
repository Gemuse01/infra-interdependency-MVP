
# Infra Interdependency MVP

This is a lightweight synthetic MVP inspired by the uploaded paper:
"Measuring the Strength of Infrastructure Interdependency Using Meta-Path-Based Dependency Index".

## What it does
- searches institutional statements
- shows Actor–Infrastructure links
- shows DI-based infrastructure dependencies
- highlights blind-spot candidates using delta_z_degree

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Files
- `data/statements.csv`: synthetic institutional statements
- `data/actor_infra_edges.csv`: actor-infrastructure edge weights
- `data/di_edges.csv`: dependency index edges
- `data/infra_metrics.csv`: blind-spot metrics
