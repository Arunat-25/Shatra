# ADR 0004 — Android-приложение на Kotlin (Jetpack Compose), Android-first

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

Игроки из России не попадают на `*.onrender.com` без VPN (сетевая
блокировка зарубежных edges). Веб-PWA решает офлайн-режимы, но требует
разового доступа для установки. Варианты «настоящего приложения»:
React Native/Expo, Capacitor-обёртка, нативный Kotlin. iOS-дистрибуция
из РФ невозможна (App Store/TestFlight: $99 + зарубежная карта + Mac),
поэтому кроссплатформенность ради iOS не нужна.

## Decision

Android-приложение — **нативно на Kotlin 2.x + Jetpack Compose
(Material 3)**, Android-only. Монорепозиторий: `mobile/` с Gradle-модулями
`:core` (чистый Kotlin: правила, бот, протокол — без Android-зависимостей)
и `:app` (Compose UI). min SDK 26, single-activity, Navigation Compose,
coroutines/Flow, Room + DataStore. Сборка APK локально; раздача —
GitHub Releases + RuStore.

Веб-версия (main) остаётся как есть: онлайн-игра на Render для
международной аудитории и как PWA для iOS-игроков.

## Consequences

- iOS не получает нативное приложение — игроки остаются на веб-PWA
  (осознанно: канал дистрибуции из РФ всё равно закрыт).
- Правила и бот пишутся заново на Kotlin (см. ADR 0005) — четвёртое
  зеркало правил; конформанс с Python-ботом обязателен.
- Две сборочные системы в одном репозитории (Gradle веб + Gradle
  Android); CI дополняется Android-джобой.
- Никаких FFI-мостов: движок на родном для платформы языке.
