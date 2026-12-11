"""datto-data — developer CLI for Datto Data Warehouse packs.

    datto list [--json] [--task <type>] [--domain digital|physical|all]
    datto info web-ui-grounding-core [--json]
    datto pull web-ui-grounding-core --grant <GRANT_ID>
    datto validate web-ui-grounding-core.parquet [--strict]
    datto verify-hash web-ui-grounding-core.parquet --slug web-ui-grounding-core
"""

__version__ = "0.1.0"
