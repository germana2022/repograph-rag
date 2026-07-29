# Code Research Demo UI V1.1

Frontend demo corregido para el flujo:

Dashboard → Agregar repositorio por GitHub URL → Chat por repositorio.

## Pantallas

1. Login
2. Dashboard
   - resumen de repositorios procesados
   - estadísticas
   - tabla de repositorios
   - agregar repositorio
   - borrar repositorio
   - abrir chat
   - logout
3. Agregar repositorio
   - Nombre del procesamiento
   - URL GitHub
   - Procesar
   - Cancelar
4. Chat del repositorio
   - interacción con `/api/v1/ask`
   - histórico guardado en SQLite

## Backend esperado

```text
GET    /api/v1/health
POST   /api/v1/repositories/analyze
DELETE /api/v1/repositories/{analysis_id}
POST   /api/v1/ask
```

Request esperado para procesar:

```json
{
  "name": "Challenge 2",
  "github_url": "https://github.com/org/repo"
}
```

## Instalación

```bash
cp .env.example .env
npm install
npm run db:generate
npm run db:push
npm run dev
```

Abrir:

```text
http://localhost:3000
```

Login demo:

```text
admin
Admin123!
```
