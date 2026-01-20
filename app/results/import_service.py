
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session
import openpyxl
import pandas as pd
import re
from datetime import datetime


class ResultImportService:
    """Сервис импорта результатов."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def import_from_excel(
        self,
        file_path: str,
        tournament_id: int,
        discipline_id: int,
        age_group_id: int,
        recorded_by_judge_id: int
    ) -> Dict:
        """
        Импортирует результаты из Excel файла.
        
        Формат Excel:
        Колонка A: Фамилия спортсмена
        Колонка B: Имя спортсмена
        Колонка C: Время (MM:SS.MS или статус DNF/DQ/DNS)
        """
        try:
            wb = openpyxl.load_workbook(file_path)
            ws = wb.active
            
            results = []
            errors = []
            
            for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                try:
                    last_name, first_name, time_str = row[0], row[1], row[2]
                    
                    # Парсим время
                    time_ms, status = self._parse_time_to_ms(time_str)
                    
                    # Ищем спортсмена
                    athlete = self._find_athlete(last_name, first_name, age_group_id)
                    if not athlete:
                        errors.append(f"Строка {row_idx}: Спортсмен {last_name} {first_name} не найден")
                        continue
                    
                    # Ищем заявку
                    entry = self._find_entry(athlete.id, discipline_id)
                    if not entry:
                        errors.append(f"Строка {row_idx}: Заявка для {last_name} {first_name} не найдена")
                        continue
                    
                    # Создаём результат
                    result = self._create_result(
                        entry_id=entry.id,
                        time_ms=time_ms,
                        status=status,
                        recorded_by=recorded_by_judge_id
                    )
                    
                    results.append(result)
                
                except Exception as e:
                    errors.append(f"Строка {row_idx}: {str(e)}")
            
            return {
                "total_rows": ws.max_row - 1,
                "successful": len(results),
                "failed": len(errors),
                "errors": errors,
                "imported_at": datetime.utcnow()
            }
        
        except Exception as e:
            return {
                "successful": 0,
                "failed": 1,
                "errors": [f"Ошибка при чтении файла: {str(e)}"]
            }
    
    def import_from_csv(
        self,
        file_path: str,
        tournament_id: int,
        discipline_id: int,
        age_group_id: int,
        recorded_by_judge_id: int
    ) -> Dict:
        """Импортирует результаты из CSV файла."""
        try:
            df = pd.read_csv(file_path)
            
            results = []
            errors = []
            
            for idx, row in df.iterrows():
                try:
                    last_name = row.get("last_name") or row.get("Фамилия")
                    first_name = row.get("first_name") or row.get("Имя")
                    time_str = row.get("time") or row.get("Время")
                    
                    # Парсим время
                    time_ms, status = self._parse_time_to_ms(time_str)
                    
                    # Ищем спортсмена и заявку
                    athlete = self._find_athlete(last_name, first_name, age_group_id)
                    if not athlete:
                        errors.append(f"Спортсмен {last_name} {first_name} не найден")
                        continue
                    
                    entry = self._find_entry(athlete.id, discipline_id)
                    if not entry:
                        errors.append(f"Заявка не найдена для {last_name} {first_name}")
                        continue
                    
                    # Создаём результат
                    result = self._create_result(
                        entry_id=entry.id,
                        time_ms=time_ms,
                        status=status,
                        recorded_by=recorded_by_judge_id
                    )
                    
                    results.append(result)
                
                except Exception as e:
                    errors.append(f"Строка {idx + 1}: {str(e)}")
            
            return {
                "total_rows": len(df),
                "successful": len(results),
                "failed": len(errors),
                "errors": errors
            }
        
        except Exception as e:
            return {
                "successful": 0,
                "failed": 1,
                "errors": [f"Ошибка при чтении CSV: {str(e)}"]
            }
    
    def import_from_api(self, data: List[Dict]) -> Dict:
        """Импортирует результаты из JSON (API)."""
        results = []
        errors = []
        
        for idx, item in enumerate(data):
            try:
                entry_id = item.get("entry_id")
                time_str = item.get("time")
                status = item.get("status", "ok")
                
                if not entry_id:
                    errors.append(f"Запись {idx}: entry_id не указан")
                    continue
                
                time_ms, parsed_status = self._parse_time_to_ms(time_str, status)
                
                result = self._create_result(
                    entry_id=entry_id,
                    time_ms=time_ms,
                    status=parsed_status,
                    recorded_by=item.get("recorded_by")
                )
                
                results.append(result)
            
            except Exception as e:
                errors.append(f"Запись {idx}: {str(e)}")
        
        return {
            "total_records": len(data),
            "successful": len(results),
            "failed": len(errors),
            "errors": errors
        }
    
    # ========================================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ========================================================================
    
    def _parse_time_to_ms(
        self,
        time_str: str,
        default_status: str = "ok"
    ) -> Tuple[Optional[int], str]:
        """
        Парсит время из различных форматов.
        
        Поддерживаемые форматы:
        - MM:SS.MS (1:23.45)
        - MM:SS (1:23)
        - DNF, DQ, DNS
        
        Returns:
            (time_ms, status)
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
                return total_ms, "ok"
        
        except Exception:
            pass
        
        # Если не смогли спарсить, считаем что DNF
        return None, "dnf"
    
    def _find_athlete(self, last_name: str, first_name: str, age_group_id: int):
        """Ищет спортсмена по ФИ и возрастной группе."""
        from models import Athlete
        
        return self.db.query(Athlete)\
            .filter_by(last_name=last_name, first_name=first_name, age_group_id=age_group_id)\
            .first()
    
    def _find_entry(self, athlete_id: int, discipline_id: int):
        """Ищет заявку спортсмена на дисциплину."""
        from models import Entry
        
        return self.db.query(Entry)\
            .filter_by(athlete_id=athlete_id, discipline_id=discipline_id)\
            .first()
    
    def _create_result(
        self,
        entry_id: int,
        time_ms: Optional[int],
        status: str,
        recorded_by: Optional[int] = None,
        notes: Optional[str] = None
    ):
        """Создаёт результат в БД."""
        from models import Result
        
        result = Result(
            entry_id=entry_id,
            time_ms=time_ms,
            status=status,
            recorded_by=recorded_by,
            notes=notes
        )
        
        self.db.add(result)
        self.db.commit()
        
        return result
