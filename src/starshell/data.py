# Domain -> (HF dataset repo, split). Most domains use split "train".
#
# ESMERALDA names each generation run's split after its timestamp instead of
# "train", and new runs land periodically. "esmeralda" always points at the
# current run; to pin an older run, add it as its own versioned entry (e.g.
# "esmeralda_20260622") rather than overwriting "esmeralda" — both remain
# selectable via --domain.
DOMAIN_DATASETS = {
    "servicenow": ("servicenow-ai/servicenow-tasks", "train"),
    "gitlab": ("servicenow-ai/gitlab-tasks", "train"),
    "erpnext": ("servicenow-ai/erpnext-tasks", "train"),
    "esmeralda": ("ServiceNow-AI/ESMERALDA", "20260720_122917"),
    "esmeralda_20260622": ("ServiceNow-AI/ESMERALDA", "20260622_165351"),
}
