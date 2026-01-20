
class ResultsConfig:
    """Конфигурация параметров системы результатов."""
    
    # ========================================================================
    # СИСТЕМА ОЧКОВ
    # ========================================================================
    
    # Стандартная система очков (личные дисциплины)
    PLACE_POINTS_STANDARD = {
        1: 25,  2: 22,  3: 20,  4: 18,  5: 16,
        6: 15,  7: 14,  8: 13,  9: 12, 10: 11, 11: 10, 12: 9
    }
    
    # Система очков для эстафет (x2 от личных)
    PLACE_POINTS_RELAY = {
        k: v * 2 for k, v in PLACE_POINTS_STANDARD.items()
    }
    
    TEAM_STANDINGS_DISCIPLINE_ID = 999  # ID дисциплины для командного зачета
    TEAM_STANDINGS_AGE_GROUP_ID = 4
    # ========================================================================
    # ОГРАНИЧЕНИЯ
    # ========================================================================
    
    MAX_DISCIPLINES_PER_ATHLETE = 3  # Максимум дисциплин на спортсмена
    MAX_TIME_MS = 3600000  # 1 час в миллисекундах
    MIN_TIME_MS = 10  # Минимальное время
    
    # ========================================================================
    # ВОЗРАСТНЫЕ ГРУППЫ
    # ========================================================================
    
    AGE_GROUPS_CONFIG = {
        1: {
            "name": "8-11 лет",
            "min_age": 8,
            "max_age": 11,
            "min_team_size": 0,
            "max_team_size": 0,  # 0 = нет командного зачета
        },
        2: {
            "name": "12-14 лет",
            "min_age": 12,
            "max_age": 14,
            "min_team_size": 0,
            "max_team_size": 0,
        },
        3: {
            "name": "15-17 лет",
            "min_age": 15,
            "max_age": 17,
            "min_team_size": 0,
            "max_team_size": 0,
        },
        4: {
            "name": "18+ лет",
            "min_age": 18,
            "max_age": 100,
            "min_team_size": 4,  # Минимум 4 человека в команде
            "max_team_size": 6,  # Максимум 6 человек
        }
    }
    
    # ========================================================================
    # ТРЕБОВАНИЯ К КОМАНДАМ (только 18+ лет)
    # ========================================================================
    
    TEAM_COMPOSITION = {
        "min_males": 2,     # Минимум 2 мужчины
        "min_females": 2,   # Минимум 2 женщины
    }
    
    # ========================================================================
    # ДИСЦИПЛИНЫ И СПЕЦИАЛЬНЫЕ НАСТРОЙКИ
    # ========================================================================
    
    DISCIPLINES_CONFIG = {
        # Пример: 1 - 50м вольный стиль, обычная дисциплина
        1: {"name": "50м вольный стиль", "is_relay": False},
        # Пример: 5 - эстафета, требует x2 очков
        5: {"name": "Эстафета 4x50м", "is_relay": True},
    }
    
    # ========================================================================
    # ЛОКАЛИЗАЦИЯ (Русский язык)
    # ========================================================================
    
    ERROR_MESSAGES = {
        "athlete_not_found": "Спортсмен не найден в БД",
        "entry_not_found": "Заявка спортсмена не найдена",
        "invalid_time": "Неправильный формат времени",
        "time_too_long": "Время больше допустимого (1 час)",
        "time_negative": "Время не может быть отрицательным",
        "invalid_status": "Неправильный статус результата",
        "duplicate_result": "Результат для этой заявки уже существует",
        "file_not_found": "Файл не найден",
        "invalid_file_format": "Неправильный формат файла",
        "tournament_not_found": "Турнир не найден",
        "discipline_not_found": "Дисциплина не найдена",
        "age_group_not_found": "Возрастная группа не найдена",
        "judge_not_found": "Судья не найден в БД",
    }
    
    SUCCESS_MESSAGES = {
        "results_imported": "Результаты успешно импортированы",
        "results_calculated": "Места и очки рассчитаны",
        "standings_finalized": "Итоги финализированы",
        "result_validated": "Результат успешно проверен",
        "result_updated": "Результат обновлен",
    }
    
    # ========================================================================
    # МЕТОДЫ УТИЛИТ
    # ========================================================================
    
    @staticmethod
    def get_age_group_by_age(age: int) -> int:
        """Определяет возрастную группу по возрасту."""
        for group_id, config in ResultsConfig.AGE_GROUPS_CONFIG.items():
            if config["min_age"] <= age <= config["max_age"]:
                return group_id
        return None
    
    @staticmethod
    def get_points_for_place(place: int, is_relay: bool = False) -> int:
        """Получает очки для места."""
        points_map = (
            ResultsConfig.PLACE_POINTS_RELAY 
            if is_relay 
            else ResultsConfig.PLACE_POINTS_STANDARD
        )
        return points_map.get(place, 0)
    
    @staticmethod
    def parse_time_to_ms(time_str: str) -> tuple:
        """
        Парсит время в миллисекунды.
        
        Поддерживаемые форматы:
        - MM:SS.MS (1:23.45)
        - MM:SS (1:23)
        - DNF, DQ, DNS
        
        Returns:
            (time_ms: int or None, status: str)
        """
        if not time_str:
            return None, "dns"
        
        time_str = str(time_str).strip().upper()
        
        # Проверяем специальные статусы
        if time_str in ["DNF", "DQ", "DNS"]:
            return None, time_str.lower()
        
        # Парсим время MM:SS.MS или MM:SS
        try:
            parts = time_str.split(":")
            if len(parts) == 2:
                minutes = int(parts[0])
                seconds_parts = parts[1].split(".")
                seconds = int(seconds_parts[0])
                milliseconds = int(seconds_parts[1]) if len(seconds_parts) > 1 else 0
                
                total_ms = (minutes * 60 + seconds) * 1000 + milliseconds
                
                # Проверяем ограничения
                if total_ms < ResultsConfig.MIN_TIME_MS:
                    raise ValueError("Время слишком короткое")
                if total_ms > ResultsConfig.MAX_TIME_MS:
                    raise ValueError("Время больше допустимого")
                
                return total_ms, "ok"
        except Exception:
            pass
        
        # Если не смогли спарсить, считаем что DNF
        return None, "dnf"
    
    @staticmethod
    def format_time_from_ms(time_ms: int) -> str:
        """Форматирует время из миллисекунд в строку MM:SS.MS."""
        if time_ms is None:
            return "-"
        
        total_seconds = time_ms // 1000
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        milliseconds = time_ms % 1000
        
        return f"{minutes:02d}:{seconds:02d}.{milliseconds:03d}"
    
    @staticmethod
    def get_error_message(error_key: str) -> str:
        """Получает локализованное сообщение об ошибке."""
        return ResultsConfig.ERROR_MESSAGES.get(
            error_key,
            "Неизвестная ошибка"
        )
    
    @staticmethod
    def get_success_message(success_key: str) -> str:
        """Получает локализованное сообщение об успехе."""
        return ResultsConfig.SUCCESS_MESSAGES.get(
            success_key,
            "Успешно"
        )
