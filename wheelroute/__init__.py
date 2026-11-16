"""Shared code for the elevation-data-source comparison of wheelchair routing.

Modules
-------
config     paths and analysis settings (regions, thresholds, sample seeds)
network    load the pedestrian network and compute link slopes
dem        load Copernicus DEM GLO-30 tiles
screening  link screening rules (steps, slope, width)
sampling   distance-stratified origin-destination (O-D) sampling
routing    baseline routes and route status after screening
stats      agreement index and paired tests
"""
