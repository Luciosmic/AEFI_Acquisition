"""
hdf5_step_format - How the computed steps are laid out in an HDF5 file (see hdf5_step_format_intention.md).
"""

# One group per step, named after the step, at the root of the file.
STEP_GROUP_PREFIX = "/"
DATA_DATASET = "data"

# Attributes of a step group.
TIMESTAMP_ATTR = "timestamp"
STEP_NAME_ATTR = "step_name"
DATA_SHAPE_ATTR = "data_shape"
DATA_DTYPE_ATTR = "data_dtype"

# Attributes of the file root.
PROCESSING_HISTORY_ATTR = "processing_history"
SOURCE_CSV_ATTR = "source_csv"
LOAD_TIMESTAMP_ATTR = "load_timestamp"
SOURCE_SHA256_ATTR = "source_sha256"  # SHA-256 of the CSV that was read
SOURCE_ACTIVITY_ID_ATTR = "source_activity_id"  # provenance.activity.id of the acquisition parameters file
SOURCE_DECLARED_SHA256_ATTR = "source_declared_sha256"  # SHA-256 the acquisition recorded for that CSV (data.files)
SOURCE_SHA256_MATCHES_ATTR = "source_sha256_matches"  # whether the two hashes are equal; absent when none is declared

# The points as read from the CSV: a group beside the steps, never a step.
RAW_SCAN_GROUP = "raw_scan"
RAW_POSITIONS_DATASET = "positions"
RAW_VALUES_DATASET = "values"
RAW_CHANNEL_NAMES_ATTR = "channel_names"
RAW_ORDER_DATASET = "acquisition_order"  # number of each point in time; absent when the CSV does not give it

# What was done about the jumps of the primary field: a group beside the steps, never a step. Scalars are attributes,
# arrays are datasets, tables are JSON texts in datasets (an attribute holds 64 KB at most).
JUMP_COMPENSATION_GROUP = "jump_compensation"

# What was done line by line: the baseline removed from each line of scan and the primary field read at its ends. A group
# beside the steps, never a step; per-line values are datasets, one row per line in time order, complex I + iQ per axis.
LINE_COMPENSATION_GROUP = "line_compensation"

# With the interpolated step, when it went over points left empty: which of its points, and how many.
FILLED_POINTS_DATASET = "filled_points_mask"
FILLED_POINTS_ATTR = "filled_points"

NOT_STEPS = frozenset({RAW_SCAN_GROUP, JUMP_COMPENSATION_GROUP, LINE_COMPENSATION_GROUP})


def step_group_name(step_name: str) -> str:
    """Name of the HDF5 group that holds a step."""
    return f"{STEP_GROUP_PREFIX}{step_name}"


def processing_store_path(acquisition_file: str) -> str:
    """
    Where the computed steps of an acquisition live.

    The acquisition's `.h5`, which the post-processing creates (the acquisition exports the CSV only): the steps, the raw
    points re-read from the CSV and their provenance are one file. The single place to change if they split.
    """
    return acquisition_file
