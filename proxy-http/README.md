# Proxy HTTP con Caché

Proyecto de investigación — Sistemas Operativos II  
Universidad Latina de Costa Rica | Facultad de Ingenierías en TICs  
**Estudiante:** Adrián Alonso Castro Mora  
**Profesor:** Carlos Andrés Méndez Rodríguez

---

## Descripción

Servidor proxy HTTP con mecanismo de caché en dos niveles (RAM y disco), implementado en Python 3 y contenerizado con Docker sobre Ubuntu. El sistema actúa como intermediario entre clientes y servidores web, reduciendo la sobrecarga en servidores de destino al interceptar y responder solicitudes HTTP repetidas directamente desde caché.

**Problema que resuelve:** En redes universitarias, múltiples usuarios acceden simultáneamente a los mismos recursos en línea, generando solicitudes redundantes que saturan los servidores de destino. Este proxy absorbe ese tráfico repetido sin necesidad de contactar al servidor original cada vez.

---

## Características

- Caché en dos niveles: RAM (acceso inmediato) y disco (persistencia entre reinicios)
- Manejo concurrente de múltiples clientes mediante hilos (`threading`)
- Soporte para HTTP y HTTPS (método `CONNECT`)
- Identificación de entradas de caché mediante hash MD5 de la URL
- TTL configurable por entrada (por defecto 60 segundos)
- Endpoint para limpiar la caché (`/clear-cache`)
- Logs detallados: CACHE HIT, CACHE MISS, hit rate acumulado y latencia

---

## Resultados obtenidos

| Prueba | Sin caché | Con caché | Observación |
|--------|-----------|-----------|-------------|
| Solicitud 1 | ~350 ms | — (MISS) | Primer acceso, sin entrada en caché |
| Solicitud 2 | ~350 ms | < 5 ms (HIT) | Reducción > 98% en latencia |
| Solicitud 3 | ~350 ms | < 5 ms (HIT) | Hit rate acumulado: 66.7% |
| 5 clientes simultáneos | ~350 ms c/u | < 5 ms c/u (HIT) | Sin errores de concurrencia |

---

## Requisitos

- Windows con WSL2 activo
- Ubuntu 22.04 (dentro de WSL2)
- Docker instalado en Ubuntu
- Python 3.x (incluido en el contenedor)

---

## Instalación y uso

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/proxy-http.git
cd proxy-http
```

### 2. Construir el contenedor

```bash
docker build -t proxy-http .
```

### 3. Levantar el proxy

```bash
docker compose up -d
```

### 4. Verificar que está corriendo

```bash
docker ps
docker logs proxy-http
```

### 5. Probar el proxy

```bash
# Primera solicitud (CACHE MISS)
curl --proxy http://localhost:8888 http://example.com -o /dev/null -s -w "Tiempo: %{time_total}s\n"

# Segunda solicitud (CACHE HIT)
curl --proxy http://localhost:8888 http://example.com -o /dev/null -s -w "Tiempo: %{time_total}s\n"

# 5 clientes simultáneos
for i in {1..5}; do
  curl --proxy http://localhost:8888 http://example.com -o /dev/null -s -w "Cliente $i: %{time_total}s\n" &
done
wait

# Ver logs en tiempo real
docker logs proxy-http -f
```

### 6. Limpiar caché

```bash
curl --proxy http://localhost:8888 http://clear-cache
```

### 7. Detener el proxy

```bash
docker compose down
```

---

## Estructura del proyecto

```
proxy-http/
├── proxy.py            # Servidor proxy principal
├── Dockerfile          # Imagen Docker basada en Ubuntu 22.04
├── docker-compose.yml  # Orquestación del contenedor y volumen de caché
├── requirements.txt    # Dependencias Python (solo librería estándar)
├── .gitignore          # Archivos excluidos del repositorio
├── cache/              # Directorio de caché en disco (generado automáticamente)
└── README.md           # Este archivo
```

---

## Arquitectura

```
Cliente (curl)
     │
     ▼
Proxy HTTP :8888
     │
     ├─► Consulta caché RAM
     │        │
     │        ├─ HIT → Responde directamente al cliente
     │        │
     │        └─ MISS → Consulta caché disco
     │                      │
     │                      ├─ HIT → Responde al cliente
     │                      │
     │                      └─ MISS → Reenvía al servidor real
     │                                    │
     │                                    └─► Guarda en caché RAM + disco
     │                                              │
     └──────────────────────────────────────────────► Responde al cliente
```

---

## Configuración

En `proxy.py` puedes ajustar:

```python
HOST = "0.0.0.0"   # Interfaz de escucha
PORT = 8888         # Puerto del proxy
CACHE_TTL = 60      # Tiempo de vida de entradas en caché (segundos)
CACHE_DIR = "cache" # Directorio de caché en disco
```

---

## Tecnologías utilizadas

| Tecnología | Uso |
|------------|-----|
| Python 3.x | Implementación del proxy |
| `socket` | Comunicación TCP cliente-servidor |
| `threading` | Manejo concurrente de clientes |
| `hashlib` | Hash MD5 para claves de caché |
| `os` | Gestión de caché en disco |
| Docker | Contenerización del entorno |
| Ubuntu 22.04 | Sistema operativo del contenedor |
| WSL2 | Backend de Docker en Windows |
| Docker Compose | Orquestación del contenedor |

---

## Referencias

- Fielding, R., & Reschke, J. (2014). *HTTP/1.1: Message Syntax and Routing* (RFC 7230). https://www.rfc-editor.org/rfc/rfc7230
- Fielding, R., & Reschke, J. (2014). *HTTP/1.1: Caching* (RFC 7234). https://www.rfc-editor.org/rfc/rfc7234
- Kurose, J. F., & Ross, K. W. (2017). *Computer Networking: A Top-Down Approach* (7th ed.). Pearson.
- Tanenbaum, A. S., & Wetherall, D. (2011). *Computer Networks* (5th ed.). Pearson.
- Merkel, D. (2014). Docker: Lightweight Linux containers. *Linux Journal*, 2014(239).
