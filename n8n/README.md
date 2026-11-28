# Integración de Telegram y n8n

## Configuración local

1. Desde la raíz del repositorio, crea `.env` a partir de `.env.example` si todavía no existe. Levanta el stack con `docker compose up -d --build`. Comprueba FastAPI en `http://localhost:8000/health` y abre n8n en `http://localhost:5678`.
2. En n8n, importa los dos JSON de `n8n/workflows/` con **Import from File**. En cada nodo Telegram, selecciona una credencial **Telegram API** de la instancia. Usa un bot de pruebas propio o coordina el uso del bot compartido: Telegram registra un solo webhook por bot.
3. Para recibir mensajes, configura `WEBHOOK_URL` en `.env` con la URL HTTPS pública de pruebas y aplica el cambio con `docker compose up -d --force-recreate n8n`. Accede al editor por localhost. Si usas un túnel, limita el acceso público a la ruta del Telegram Trigger y mantén el webhook de alertas y el editor fuera de la exposición pública.
4. En el flujo de alertas, reemplaza `CONFIGURAR_CHAT_ID_ODONTOLOGO` por el ID del chat acordado. Para pruebas, usa tu chat con el bot y envíale `/start` desde Telegram antes del primer aviso.
5. Deja los flujos importados sin publicar mientras los pruebas. Si tienes otra copia del mismo flujo escuchando, detén esa ejecución antes. Para la integración final, publica el flujo de alertas de forma que FastAPI pueda usar `http://n8n:5678/webhook/alerta-urgencia` por la red interna de Compose.

## Coordinación entre módulos

- **Integrante 4 (n8n y Telegram).** Importa y configura los dos flujos, asigna la credencial Telegram API y el chat receptor de prueba, y verifica cada flujo antes de la prueba conjunta.
- **Integrante 2 (triaje).** Implementa `POST /api/triaje` con el contrato de `src/schemas.py` y envía la alerta a `N8N_ALERT_WEBHOOK_URL` cuando la evaluación la requiera. Puede avanzar con la URL y el JSON de ejemplo. Cuando su endpoint esté disponible, valida junto con el Integrante 4 el recorrido completo desde Telegram y el envío automático.
- **Integrante 1 (datos).** Proporciona el tarifario y la persistencia al triaje. Para la prueba conjunta, verifica que la consulta se guardó y, cuando aplique, que quedó registrada la alerta.
- **Integrante 3 (Streamlit).** Puede desarrollar la vista web con el contrato de FastAPI. Su participación en la prueba conjunta permite verificar que una consulta originada en la web también genere una alerta de Telegram cuando corresponda.
- **Integrante 5 (infraestructura).** Mantiene la conectividad interna entre FastAPI y n8n en Compose y configura el acceso HTTPS de Telegram en el entorno elegido. Le corresponde preservar la URL interna del webhook de alertas y definir cómo se configura la instancia para el despliegue.

## Contrato para el módulo de triaje

El flujo del paciente hace `POST http://api:8000/api/triaje` con `paciente`, `canal: "telegram"` y `mensaje`. Los comandos y los mensajes inválidos se resuelven en n8n. Para responder por Telegram, la API debe devolver `respuesta_paciente` como texto no vacío. El flujo espera hasta 45 segundos y no reintenta el POST automáticamente, porque puede registrar una consulta o disparar una alerta. Si la API falla o la respuesta no trae texto válido, el usuario recibe un aviso genérico.

FastAPI decide cuándo solicitar una alerta. Envía al webhook un JSON con `paciente`, `canal` y `resumen_odontologo`. El flujo de n8n entrega el aviso al receptor configurado. En la configuración actual, una respuesta inmediata del webhook acredita recepción; confirma el resultado del nodo Telegram por separado.

### Probar la salida desde el contenedor de FastAPI

Esta prueba comprueba la red interna de Compose y el contrato del webhook sin ejecutar el triaje ni consumir créditos de IA.

1. Importa y configura el flujo 02 con un bot y un chat de pruebas. Detén cualquier copia que ya use la misma ruta y publica el flujo 02 en la instancia de pruebas. El endpoint de producción de n8n usa `/webhook/`, que es la ruta configurada en Compose.
2. Desde PowerShell, en la raíz del repositorio, ejecuta el siguiente bloque. Enviará una alerta ficticia al chat que configuraste.

```powershell
$enviarAlerta = @"
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

payload = json.load(sys.stdin)
request = Request(
    os.environ['N8N_ALERT_WEBHOOK_URL'],
    data=json.dumps(payload).encode('utf-8'),
    headers={'Content-Type': 'application/json'},
    method='POST',
)

try:
    with urlopen(request, timeout=10) as response:
        print(f'HTTP {response.status}: n8n acepto la solicitud.')
except HTTPError as error:
    sys.exit(f'HTTP {error.code}: revisa que el flujo 02 este publicado y la ruta sea correcta.')
except (URLError, TimeoutError):
    sys.exit('No se pudo conectar al webhook. Revisa n8n, Compose y N8N_ALERT_WEBHOOK_URL.')
"@

Get-Content -LiteralPath 'n8n/alerta_ejemplo.json' -Raw | docker compose exec -T api python -c "$enviarAlerta"
```

3. Comprueba el resultado del nodo **Telegram** en **Executions** y busca la alerta en el chat de prueba. El HTTP 2xx por sí solo confirma que n8n aceptó la solicitud. El mensaje en el chat verifica el envío.

Para implementar el triaje, usa la URL de `N8N_ALERT_WEBHOOK_URL` y el cuerpo de `n8n/alerta_ejemplo.json` como referencia. El campo `alerta_disparada` del esquema actual indica que n8n confirmó la recepción. Cuando el triaje real esté conectado, repite con una consulta normal y otra que active la regla. Comprueba el registro de ambas y la llegada del aviso solo en el caso que lo activa.

## Pruebas de entrega

| Caso | Resultado esperado |
| --- | --- |
| `/start`, `/ayuda` o `/help` en privado | Bienvenida con ejemplo y aviso orientativo. El nodo HTTP no se ejecuta. |
| Foto, audio, texto de dos caracteres o de más de 2000 | Instrucción para enviar una consulta de texto válida. El nodo HTTP no se ejecuta. |
| Texto válido en un chat privado | FastAPI recibe el cuerpo acordado y el mismo chat recibe `respuesta_paciente`. |
| Error HTTP, tiempo de espera o respuesta sin texto | El usuario recibe un aviso genérico. Para simular un error HTTP, cambia temporalmente la ruta de FastAPI a una inexistente en una copia importada y luego corrígela. |
| Alerta ficticia al webhook | El chat de prueba recibe paciente, canal y resumen. En modo de prueba, usa **Listen for test event** y el endpoint local `http://localhost:5678/webhook-test/alerta-urgencia`. |
| Consulta normal y caso de alerta con el triaje integrado | Las consultas quedan en PostgreSQL. Solo el caso que activa la regla genera el aviso sin lanzar un POST manual. |

Usa datos ficticios para las pruebas y las capturas. Los JSON se versionan sin credenciales, datos fijados ni IDs personales de chat.
