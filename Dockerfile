# rpg_trajectory_evaluation (Zhang & Scaramuzza, IROS 2018) -- headless, CPU-only replication image.
#
# The toolbox is pure Python (numpy + matplotlib + colorama + PyYAML + ruamel.yaml). Upstream says
# "python2 only", but the current master already runs on Python 3, so this image uses Ubuntu 22.04
# (Python 3.10, distro numpy/matplotlib). The plotting code forces `usetex=True`, so a minimal
# TeX Live (+ cm-super, dvipng) is installed; matplotlib uses the Agg backend (no display).
#
# Build:
#   docker build --progress=plain -t osrr/uzh-rpg__rpg_trajectory_evaluation:demo .
# Run the demo (single + multi-trajectory analyses on the bundled EuRoC results, plus a synthetic
# sanity test; prints "[demo] RESULT: PASS|FAIL"):
#   docker run --rm --cpus=3 --name osrr_rpgtraj osrr/uzh-rpg__rpg_trajectory_evaluation:demo
# Keep the outputs (plots, saved_results, tex tables) on the host:
#   docker run --rm --cpus=3 --name osrr_rpgtraj -u $(id -u):$(id -g) -v $PWD/demo_out:/out \
#       osrr/uzh-rpg__rpg_trajectory_evaluation:demo
# Options (env): DEMO_FULL=1 also runs the 10-trial euroc_vislam_mono comparison (11 datasets x 2
# algorithms x 10 runs; pure-Python relative errors, expect hours on 3 cores); DEMO_OUT [/out].
# Use the toolbox on your own data:
#   docker run --rm --cpus=3 -v /path/to/result_folder:/data osrr/uzh-rpg__rpg_trajectory_evaluation:demo \
#       python3 scripts/analyze_trajectory_single.py /data --png
FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    MPLBACKEND=Agg \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-numpy python3-matplotlib python3-colorama python3-yaml python3-ruamel.yaml \
        texlive-latex-base texlive-latex-extra texlive-fonts-recommended cm-super dvipng ghostscript \
    && rm -rf /var/lib/apt/lists/*

# The scripts call `notify-send` at the end (desktop notification); provide a no-op.
RUN printf '#!/bin/sh\nexit 0\n' > /usr/local/bin/notify-send && chmod +x /usr/local/bin/notify-send

WORKDIR /opt/rpg_trajectory_evaluation
COPY . /opt/rpg_trajectory_evaluation
RUN chmod +x docker/*.sh

CMD ["/opt/rpg_trajectory_evaluation/docker/run_demo.sh"]
