"""Create a separate longer Lanikai floor for inspecting reported gaps.

The geometry remains an artistic approximation using unaligned source datums;
this standalone trial does not change the playable project.
"""
import build_lanikai_shallow_floor_experiment as floor

floor.SHORE_BOUNDS=(1140.0,-650.0,1340.0,-350.0)
floor.WIDE_END_OUTPUT=floor.DERIVED/'noaa_10335_lanikai_shallow_floor_extended_experiment'
floor.main(wide_ends=True)
