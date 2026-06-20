# Env Vault — CLI Dockerfile (standalone CLI tool)
FROM python:3.12-slim

WORKDIR /app

# Install CLI
COPY cli/ ./cli/
RUN pip install ./cli/

ENTRYPOINT ["env-vault"]
CMD ["--help"]
