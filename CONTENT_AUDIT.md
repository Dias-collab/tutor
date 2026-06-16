# Аудит контента — English File 4th Upper-Intermediate (B2)

Результат разбора архива `English File Upper-Intermediate.zip` (1.29 ГБ).
Зафиксировано: 2026-06-11.

## Состав

| Материал | Объём | Текстовый слой | Метод извлечения |
|---|---|---|---|
| **Student's Book** (БАЗА) | 170 стр., скан 1536×1935 jpeg ~96 dpi | ❌ нет | **OCR** (Tesseract) |
| Workbook | 75 стр., скан | ❌ нет | OCR |
| SB Answers (ключи) | 243 стр., скан | ❌ нет | OCR |
| WB Answers | — скан | ❌ нет | OCR |
| Teacher's Guide | скан | ❌ нет | OCR |
| Materials / Mindmaps | 64 PDF | ✅ есть | парсинг напрямую |
| Materials / Resources | 6 PDF | ✅ есть | парсинг напрямую |
| Audio SB | 203 MP3 | — | ASR (Whisper) |
| Audio Texts | 29 MP3 | — | ASR |
| Audio WB | 33 MP3 | — | ASR |
| Video Colloquial English | 31 MP4 | — | ASR |
| Video Listening | 5 MP4 | — | ASR |
| Video Revise & Check | 5 MP4 | — | ASR |

## Ключевые выводы

1. **Основные книги — сканы-картинки.** Текст напрямую не извлекается, нужен OCR.
   Решение: **Tesseract локально** (бесплатно). Качество на апскейле ×2.2 (~210 dpi)
   проверено — текст чистый, пригоден для RAG.
2. **Mindmaps уже текстовые** — индексируются без OCR. Использовать `-unlocked` версии.
3. **Адресация контента зашита в имена файлов аудио:**
   `EF4e_UpperInt_SB_1.02.mp3` → Student's Book, File 1, трек 02.
   Это даёт прямую привязку аудио к юниту без ручной разметки.
4. **Ключи ответов (Answers)** — отдельные сканы → после OCR станут источником для
   авто-проверки упражнений (агент Grader).

## Решения по проекту

- **База индексации:** Student's Book → задаёт скелет (File 1→10, секции A/B/C, страницы).
- **OCR:** Tesseract 5.5, рендер страниц PyMuPDF ×2.2, язык `eng`.
- **ASR:** Whisper (локально) для MP3/MP4.
- **Vector DB:** ChromaDB (уже установлен).
- **Уровень:** B2 (Upper-Intermediate). Для курса «с нуля» позже до-индексировать
  Beginner/Elementary тем же пайплайном.

## Замечание

Внутри mindmap-PDF метаданные указывают «English File **third** edition», хотя пакет
помечен 4th. На структуру и пригодность контента это не влияет.
