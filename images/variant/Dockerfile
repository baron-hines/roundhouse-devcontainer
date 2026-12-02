# syntax=docker/dockerfile:1.7
# A variant: the base image plus one or more target toolchains. VARIANTS is a
# space-separated list of scripts in images/install/ (`go`, `python`, ...);
# the `all` image lists them all. `base` is the base image, passed in by
# docker-bake.hcl as a named context.
FROM base

ARG VARIANTS
ARG GO_VERSION
ARG PYTHON_VERSION
ARG OTP_VERSION
ARG ELIXIR_VERSION
ARG CRYSTAL_VERSION
ARG JAVA_VERSION
ARG GRADLE_VERSION
ARG JRUBY_VERSION
ARG DOTNET_VERSION
ARG SWIFT_VERSION

USER root
COPY images/install/ /usr/local/lib/workbench/install/
RUN for v in $VARIANTS; do echo "== $v"; "/usr/local/lib/workbench/install/$v.sh"; done \
 && rm -rf /var/lib/apt/lists/* /tmp/*
USER dev
