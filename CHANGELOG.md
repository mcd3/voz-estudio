# Historial de cambios

## 2.1.4

- Catálogo local de 30 voces de VoiceDesign con búsqueda, filtros, favoritas, escucha y selección para generar audio.
- Instalación automática de las referencias incluidas y manual actualizado.

## 2.1.3

- Tres lecturas en español y referencias de voz de hasta 30 segundos para registros nuevos.
- Barra de preparación del motor con cinco fases y tiempo transcurrido. Manual actualizado.

## 2.1.2

- Salida virtual de Wave Link para Teams sin depender de Realtek ni de una marca de auriculares. El conversor evita seleccionar altavoces físicos automáticamente.
- Guía rápida en Voz y texto y pasos de instalación, privacidad y diagnóstico en el manual. La conversión de voz mantiene los ajustes de 2.1.1.

## 2.1.1

- Cambio de voz durante la conversación sin cerrar el conversor ni reiniciar los dispositivos.
- Precarga de referencias del catálogo local y selección por bloque con Seed-VC. El motor y los parámetros de conversión se mantienen.

## 2.1.0

- El codificador descarta el silencio inicial antes de reproducir y conserva 200 ms de margen. Las pausas interiores se mantienen.
- Se recortan los extremos del MP3 con FFmpeg y se reintenta el reemplazo si Windows bloquea el archivo. Hasta 80 caracteres se espera al MP3 final.
- Se incorporan síntesis temporal y conexiones opcionales con TinyASR y Seed-VC.

## 2.0.1 · 15 de diciembre de 2026

- Restaurada la pausa final de la referencia al clonar en GPU para evitar continuaciones de ruido hasta agotar los tokens.
- El motor Base recibe el texto completo antes de generar para evitar repetir palabras de la referencia.
- Comprobado con dos generaciones consecutivas de la frase comunicada: 3,28 segundos de audio sin la coletilla de referencia; 19 pruebas automatizadas correctas.

## 2.0.0 · 4 de noviembre de 2026

- Cinco modelos: Base 0.6B/1.7B, CustomVoice 0.6B/1.7B y VoiceDesign 1.7B.
- Selección de diez idiomas y automático, con idioma independiente para las referencias.
- Creación de muestras, escucha previa y guardado idempotente como voz clonable.
- Elección explícita entre voces propias, voces inventadas y voces predefinidas.
- Instrucciones de estilo habilitadas según las capacidades de cada modelo.
- Semilla y parámetros de muestreo guardados en los JSON de generación.
- Comparaciones con carga nueva y repetición, métricas separadas y valoraciones de escucha.
- Manual de uso integrado, imprimible y disponible sin servicios externos.
- Texto de muestra de hasta 390 caracteres.
- Instaladores opcionales con revisiones de modelos fijadas; pesos y datos personales excluidos de Git.
- Preparación del motor al arrancar y cierre de los procesos de creación de voces.

Los datos existentes se conservan. La instalación normal mantiene Base 0.6B como punto de partida; Instalar-Modelos-Qwen.cmd instala los modelos adicionales.
