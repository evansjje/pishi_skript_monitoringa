#!/usr/bin/env python3
"""Мониторинг курса валют через API Центробанка РФ."""

import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple


class CurrencyMonitor:
    """Класс для мониторинга курсов валют."""

    API_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
    CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CNY"]

    def __init__(self, currencies: Optional[List[str]] = None):
        self.currencies = currencies or self.CURRENCIES
        self.previous_rates: Dict[str, float] = {}

    def fetch_rates(self) -> Dict[str, Tuple[float, float]]:
        """Получение курсов валют с API.

        Returns:
            Словарь: валюта -> (текущий курс, предыдущий курс)
        """
        try:
            with urllib.request.urlopen(self.API_URL, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as e:
            print(f"⚠️ Ошибка получения данных: {e}")
            return {}

        rates = {}
        for currency in self.currencies:
            if currency in data["Valute"]:
                current = float(data["Valute"][currency]["Value"])
                previous = float(data["Valute"][currency]["Previous"])
                rates[currency] = (current, previous)
            else:
                print(f"⚠️ Валюта {currency} не найдена в ответе API")

        return rates

    def display_rates(self, rates: Dict[str, Tuple[float, float]]) -> None:
        """Вывод курсов валют в красивом формате."""
        if not rates:
            print("❌ Нет данных для отображения")
            return

        print("\n" + "=" * 60)
        print(f"📊 КУРСЫ ВАЛЮТ | {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")
        print("=" * 60)

        for currency, (current, previous) in rates.items():
            change = current - previous
            percent = (change / previous * 100) if previous else 0

            arrow = "▲" if change > 0 else ("▼" if change < 0 else "•")
            color = "\033[92m" if change > 0 else ("\033[91m" if change < 0 else "\033[93m")
            reset = "\033[0m"

            print(f"{currency:5s} | {current:10.4f} ₽ | "
                  f"{color}{arrow} {change:+.4f} ({percent:+.2f}%){reset}")

        print("=" * 60 + "\n")

    def save_history(self, rates: Dict[str, Tuple[float, float]]) -> None:
        """Сохранение истории курсов в файл."""
        try:
            with open("/tmp/agent_projects/currency_history.json", "a") as f:
                record = {
                    "timestamp": datetime.now().isoformat(),
                    "rates": {k: v[0] for k, v in rates.items()}
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as e:
            print(f"⚠️ Не удалось сохранить историю: {e}")

    def run(self, interval: int = 60, duration: int = 3600) -> None:
        """Запуск мониторинга.

        Args:
            interval: интервал обновления в секундах
            duration: общая длительность мониторинга в секундах
        """
        print(f"🚀 Запуск мониторинга курсов валют")
        print(f"   Валюты: {', '.join(self.currencies)}")
        print(f"   Интервал: {interval} сек | Длительность: {duration} сек")
        print("   Для остановки нажмите Ctrl+C\n")

        start_time = time.time()
        try:
            while time.time() - start_time < duration:
                rates = self.fetch_rates()
                if rates:
                    self.display_rates(rates)
                    self.save_history(rates)
                    self.previous_rates = {k: v[0] for k, v in rates.items()}

                remaining = duration - (time.time() - start_time)
                if remaining > 0:
                    print(f"⏳ Следующее обновление через {min(interval, remaining):.0f} сек...")
                    time.sleep(min(interval, remaining))

        except KeyboardInterrupt:
            print("\n\n🛑 Мониторинг остановлен пользователем")
        finally:
            print("✅ Мониторинг завершен")


def main() -> int:
    """Точка входа."""
    try:
        monitor = CurrencyMonitor()
        monitor.run(interval=60, duration=3600)
        return 0
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())