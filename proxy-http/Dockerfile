FROM python:3.11-slim

WORKDIR /app

COPY proxy.py .

# Crear carpeta cache dentro del contenedor
RUN mkdir -p cache

EXPOSE 8888

CMD ["python", "-u", "proxy.py"]