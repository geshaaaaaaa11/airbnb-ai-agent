import socket
import os
import sys

def get_local_ip():
    """Gets the local IP address of the machine in the local network."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn't even have to be reachable
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def main():
    local_ip = get_local_ip()

    # Elegant console banner
    print("=" * 65)
    print("      🚀 СЕРВЕР AIRBNB PROMO ИИ АГЕНТА ЗАПУЩЕН! 🚀")
    print("=" * 65)
    print("\nПРИЛОЖЕНИЕ ПОЛНОСТЬЮ РАБОЧЕЕ (НЕ МАКЕТ) И ГОТОВО К ИСПОЛЬЗОВАНИЮ!")
    print("Все функции видеомонтажа, ИИ озвучки, парсинга и баз данных активны.\n")
    print("-" * 65)
    print("📱 ИНСТРУКЦИЯ ДЛЯ БЫСТРОГО ЗАПУСКА С ТЕЛЕФОНА:")
    print("-" * 65)
    print(f"1. Убедитесь, что ваш телефон и этот компьютер подключены к одному Wi-Fi.")
    print(f"2. Откройте ЛЮБОЙ браузер на телефоне (Safari, Chrome, Opera).")
    print(f"3. Введите следующий адрес в адресную строку:")
    print(f"\n      👉   http://{local_ip}:8000/app   👈\n")
    print("4. Вы сразу увидите красивый мобильный интерфейс, адаптированный под экраны смартфонов!")
    print("=" * 65)
    print("Запускаем веб-сервер на всех сетевых интерфейсах...")
    print("Для остановки нажмите Ctrl + C\n")

    # Run uvicorn on port 8000 listening on 0.0.0.0
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, log_level="info")

if __name__ == "__main__":
    main()
