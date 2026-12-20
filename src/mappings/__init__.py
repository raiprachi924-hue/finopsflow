"""Provider mappings: raw AWS CUR / Azure cost details -> FOCUS 1.0 (project schema)."""
from .aws import map_aws
from .azure import map_azure

MAPPERS = {"aws": map_aws, "azure": map_azure}
