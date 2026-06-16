# Интерактивный учебник English File — рабочий прототип

Агентный учебник на базе **English File 4e Upper-Intermediate (B2)**.
Подробности: [ROADMAP_AND_ARCHITECTURE.md](ROADMAP_AND_ARCHITECTURE.md),
[CONTENT_AUDIT.md](CONTENT_AUDIT.md).

## Что уже работает

- OCR всех сканов-книг (Student's Book, Workbook, Answers) → `pipeline/output/`.
- Скелет курса (10 Files × секции A/B) → `pipeline/output/SB_structure.json`.
- Индекс аудио (265 MP3 → File/трек) → `pipeline/output/audio_index.json`.
- RAG-индекс в ChromaDB (922 чанка) с привязкой к уроку/странице.
- Tutor-агент с grounding и цитированием источника.

## Установка

```powershell
pip install PyMuPDF pytesseract pillow chromadb anthropic
# Tesseract: C:\Program Files\Tesseract-OCR\tesseract.exe (уже стоит)
```

## Конвейер (как пересобрать)

```powershell
# 1. OCR книги (если нужно заново)
python pipeline/ocr_books.py "<...Student's Book.pdf>" --tag SB
python pipeline/ocr_books.py "<...Workbook.pdf>"        --tag WB
python pipeline/ocr_books.py "<...SB Answers.pdf>"      --tag ANS

# 2. Скелет курса
python pipeline/build_structure.py

# 3. RAG-индекс
python pipeline/index_chroma.py

# 4. Проверка поиска
python pipeline/index_chroma.py --query "present perfect continuous"
```

## Tutor-агент (локально, Ollama — ключ НЕ нужен)

```powershell
ollama serve            # если не запущен
python agents/tutor.py "What's the difference between the two conditionals?"
# модель по умолчанию qwen2.5:7b; сменить: $env:TUTOR_MODEL="llama3.1:8b"
# облако опционально: $env:TUTOR_BACKEND="anthropic"; $env:ANTHROPIC_API_KEY="sk-ant-..."
```

## 🖥️ Интерактивный учебник (веб)

```powershell
ollama serve
python server.py        # http://localhost:8000
```

Проще — двойной клик по **`start.bat`** (поднимает Ollama + сервер + браузер).

### 🌐 Доступ из интернета + микрофон (HTTPS)

Микрофон (вкладка «🎤 Речь») работает только в защищённом контексте — `http://localhost:8000`
**или** по публичной `https://`-ссылке. Чтобы открыть доступ онлайн:

```powershell
# двойной клик по share.bat  — или вручную:
cloudflared tunnel --url http://localhost:8000
```

Появится адрес вида `https://xxxx.trycloudflare.com` — открывайте его в браузере (с любого
устройства). Адрес **меняется при каждом запуске** и работает, пока окно туннеля открыто.
Ссылка случайная и временная; сервер без пароля, так что не публикуйте адрес где попало.

Открывает урок: **реальная страница книги (фото)** + кнопки **аудио** (играют оригинальный
MP3 в момент, без транскрипции) + панель **Tutor** (отвечает по содержанию урока).

## Как устроен процесс обучения

Каждый урок (File N · A/B) собран в `lesson_manifest.json`:

1. **Показ.** Ученик видит отсканированную страницу учебника как есть — со всеми фото,
   вёрсткой и заданиями (`assets/pages/SB/page_XXX.jpeg`).
2. **Слушать в момент.** Аудио-метки на странице (`2.9`, `5.20`…) распознаны из OCR и
   привязаны к оригинальным MP3 → ученик жмёт и слушает прямо у задания. Whisper не нужен.
3. **Понять.** Tutor (RAG по OCR-тексту + Ollama) объясняет грамматику урока и **цитирует
   страницу-источник** — объяснение всегда из самого курса, не выдумано.
4. **Тренировать + проверять.** Вкладка «✏️ Упражнения»: Exercise-агент генерирует
   задания по грамматике урока (gap-fill / выбор / трансформация), Grader проверяет
   ответ (принимает варианты) и даёт обратную связь. Всё локально на Ollama.

```powershell
# CLI:
python agents/exercise.py --lesson "Doctor, doctor! present perfect" --n 5
```

> Векторный поиск — свой `pipeline/vectorstore.py` (numpy + эмбеддинги MiniLM),
> вместо ChromaDB (был баг загрузки HNSW на Windows).

## Структура проекта

```
pipeline/
  ocr_books.py        OCR сканов -> текст
  build_structure.py  скелет курса -> SB_structure.json
  index_chroma.py     чанкинг + ChromaDB + поиск
  output/             OCR-тексты, индексы, структура
  chroma_db/          векторная база
agents/
  tutor.py            Tutor (RAG + Claude)
```

## Дальше (по roadmap)

1. Whisper-транскрипция MP3/MP4 с тайм-кодами → добавить в индекс.
2. Добавить чанки Workbook + Answers (для упражнений и авто-проверки).
3. Агенты Exercise + Grader, затем Speaking (произношение), Planner, чат-UI.
## Gemini backend

The app can use Gemini instead of Ollama for all agent calls that previously
used `_ollama(...)`.

```powershell
$env:TUTOR_BACKEND="gemini"
$env:GEMINI_API_KEY="your_key_here"
$env:GEMINI_MODEL="gemini-2.5-flash"
python server.py
```

Quick standalone Gemini test:

```powershell
$env:GEMINI_API_KEY="your_key_here"
python agents/gemini_call.py "Explain present perfect continuous in one sentence."
```

Or use:

```powershell
start-gemini.bat
```

`start.bat` and `share.bat` still use Ollama by default. If `TUTOR_BACKEND=gemini`
is set, they skip starting Ollama and use `GEMINI_API_KEY` instead.
