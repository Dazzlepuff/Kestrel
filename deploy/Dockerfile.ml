# Build with a locally cached Kestrel image and a verified Linux wheelhouse.
# The dependency stage keeps downloaded wheels out of the final image.
ARG KESTREL_BASE_IMAGE=kestrel:local
FROM ${KESTREL_BASE_IMAGE} AS dependencies
USER root
COPY requirements-ml-runtime.txt /tmp/requirements-ml-runtime.txt
COPY wheelhouse/ /tmp/wheels/
RUN python -m pip install --no-index --find-links=/tmp/wheels \
    --ignore-installed --prefix=/opt/ml -r /tmp/requirements-ml-runtime.txt

FROM ${KESTREL_BASE_IMAGE}
USER root
COPY --from=dependencies /opt/ml/ /usr/local/
COPY src /app/src
COPY scripts /app/scripts
COPY data/domains/taxonomy.json /app/data/domains/taxonomy.json
COPY data/demo-websites.txt /app/data/demo-websites.txt
ENV OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 KESTREL_TORCH_THREADS=1
USER kestrel
