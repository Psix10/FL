-- ============================================================================
-- ПОЛНАЯ СХЕМА БД для системы результатов
-- ============================================================================
-- Версия: 1.0
-- Дата: 17 января 2026
-- СУБД: PostgreSQL 13+
-- ============================================================================

-- ============================================================================
-- 1. СОЗДАНИЕ ENUM ТИПОВ
-- ============================================================================

CREATE TYPE result_status AS ENUM ('ok', 'dnf', 'dq', 'dns');
COMMENT ON TYPE result_status IS 'Статусы результатов: OK, DNF (не финишировал), DQ (дисквалифицирован), DNS (не стартовал)';


-- ============================================================================
-- 2. ТАБЛИЦА РЕЗУЛЬТАТОВ (основная)
-- ============================================================================

CREATE TABLE IF NOT EXISTS results (
    id SERIAL PRIMARY KEY,
    
    -- Связь с заявкой
    entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    
    -- Основные данные результата
    time_ms INTEGER CHECK (time_ms IS NULL OR time_ms > 0),
    status result_status NOT NULL DEFAULT 'ok',
    
    -- Место и очки (рассчитываются автоматически)
    place INTEGER,
    points INTEGER NOT NULL DEFAULT 0,
    
    -- Служебные поля
    recorded_at TIMESTAMP NOT NULL DEFAULT NOW(),
    recorded_by INTEGER REFERENCES judges(id) ON DELETE SET NULL,
    notes TEXT,
    
    -- Ограничение: один результат на заявку
    CONSTRAINT uq_result_per_entry UNIQUE(entry_id)
);

-- Индексы
CREATE INDEX idx_results_entry_id ON results(entry_id);
CREATE INDEX idx_results_status ON results(status);
CREATE INDEX idx_results_place ON results(place) WHERE place IS NOT NULL;
CREATE INDEX idx_results_recorded_at ON results(recorded_at);

COMMENT ON TABLE results IS 'Результаты спортсменов в отдельных дисциплинах';
COMMENT ON COLUMN results.time_ms IS 'Время финиша в миллисекундах (NULL для DQ/DNF/DNS)';
COMMENT ON COLUMN results.status IS 'Статус: OK (завершен), DNF (не финишировал), DQ (дисквалифицирован), DNS (не стартовал)';
COMMENT ON COLUMN results.place IS 'Место в дисциплине (рассчитывается при обработке)';
COMMENT ON COLUMN results.points IS 'Очки за место (рассчитываются по системе очков)';


-- ============================================================================
-- 3. ТАБЛИЦА ИТОГОВЫХ РЕЗУЛЬТАТОВ (дежурная таблица)
-- ============================================================================

CREATE TABLE IF NOT EXISTS final_standings (
    id SERIAL PRIMARY KEY,
    
    -- Контекст
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    discipline_id INTEGER NOT NULL REFERENCES disciplines(id) ON DELETE CASCADE,
    age_group_id INTEGER NOT NULL REFERENCES age_groups(id) ON DELETE CASCADE,
    
    -- Личные результаты (athlete_id не NULL, team_id NULL)
    athlete_id INTEGER REFERENCES athletes(id) ON DELETE CASCADE,
    
    -- Командные результаты (team_id не NULL, athlete_id NULL)
    team_id INTEGER REFERENCES teams(id) ON DELETE CASCADE,
    
    -- Итоговые данные
    place INTEGER NOT NULL,
    points INTEGER NOT NULL DEFAULT 0,
    time_ms INTEGER,
    
    -- Статистика
    completed_disciplines INTEGER DEFAULT 0,
    dnf_count INTEGER DEFAULT 0,
    dq_count INTEGER DEFAULT 0,
    dns_count INTEGER DEFAULT 0,
    
    -- Служебные поля
    calculated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Ограничение: один результат на дисциплину-возраст
    CONSTRAINT uq_standing_per_discipline UNIQUE(
        tournament_id, discipline_id, age_group_id, athlete_id, team_id
    )
);

CREATE INDEX idx_final_standings_tournament_id ON final_standings(tournament_id);
CREATE INDEX idx_final_standings_athlete_id ON final_standings(athlete_id);
CREATE INDEX idx_final_standings_team_id ON final_standings(team_id);
CREATE INDEX idx_final_standings_place ON final_standings(place);

COMMENT ON TABLE final_standings IS 'Итоговые результаты - дежурная таблица для быстрого доступа';
COMMENT ON COLUMN final_standings.athlete_id IS 'ID спортсмена (для личных итогов)';
COMMENT ON COLUMN final_standings.team_id IS 'ID команды (для командных итогов, только 18+)';


-- ============================================================================
-- 4. ТАБЛИЦА АУДИТ-ЛОГОВ
-- ============================================================================

CREATE TABLE IF NOT EXISTS result_audit_logs (
    id SERIAL PRIMARY KEY,
    
    -- Связь с результатом
    result_id INTEGER NOT NULL REFERENCES results(id) ON DELETE CASCADE,
    
    -- Что изменилось
    action VARCHAR(50) NOT NULL,  -- created, updated, deleted
    field_name VARCHAR(100) NOT NULL,
    old_value TEXT,
    new_value TEXT,
    
    -- Кто и когда
    changed_by INTEGER REFERENCES judges(id) ON DELETE SET NULL,
    changed_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Причина изменения
    reason TEXT  -- например: "Исправление ошибки", "Протест", "Перепроверка видео"
);

CREATE INDEX idx_result_audit_logs_result_id ON result_audit_logs(result_id);
CREATE INDEX idx_result_audit_logs_changed_at ON result_audit_logs(changed_at);
CREATE INDEX idx_result_audit_logs_changed_by ON result_audit_logs(changed_by);

COMMENT ON TABLE result_audit_logs IS 'Журнал всех изменений результатов для аудита';
COMMENT ON COLUMN result_audit_logs.action IS 'Тип операции: created (создан), updated (обновлен), deleted (удален)';
COMMENT ON COLUMN result_audit_logs.reason IS 'Причина изменения для отслеживания';


-- ============================================================================
-- 5. ПРЕДСТАВЛЕНИЯ (VIEWS) ДЛЯ УДОБСТВА ЗАПРОСОВ
-- ============================================================================

-- 5.1 Результаты с информацией о спортсмене
CREATE OR REPLACE VIEW v_results_detailed AS
SELECT 
    r.id,
    r.entry_id,
    a.id AS athlete_id,
    a.last_name || ' ' || a.first_name AS athlete_name,
    a.sex,
    ag.id AS age_group_id,
    ag.name AS age_group_name,
    t.id AS team_id,
    t.name AS team_name,
    d.id AS discipline_id,
    d.name AS discipline_name,
    r.time_ms,
    CONCAT(
        LPAD((r.time_ms / 60000)::TEXT, 2, '0'), ':',
        LPAD(((r.time_ms % 60000) / 1000)::TEXT, 2, '0'), '.',
        LPAD((r.time_ms % 1000)::TEXT, 3, '0')
    ) AS time_str,
    r.status,
    r.place,
    r.points,
    r.recorded_at
FROM results r
JOIN entries e ON r.entry_id = e.id
JOIN athletes a ON e.athlete_id = a.id
JOIN age_groups ag ON a.age_group_id = ag.id
LEFT JOIN teams t ON a.team_id = t.id
JOIN disciplines d ON e.discipline_id = d.id
WHERE r.status = 'ok';

COMMENT ON VIEW v_results_detailed IS 'Результаты с полной информацией о спортсмене, команде, дисциплине';


-- 5.2 Личный зачет по дисциплине
CREATE OR REPLACE VIEW v_discipline_standings AS
SELECT 
    fs.place,
    a.id AS athlete_id,
    a.last_name || ' ' || a.first_name AS athlete_name,
    a.sex,
    t.name AS team_name,
    d.id AS discipline_id,
    d.name AS discipline_name,
    ag.id AS age_group_id,
    ag.name AS age_group_name,
    fs.time_ms,
    fs.points
FROM final_standings fs
JOIN athletes a ON fs.athlete_id = a.id
LEFT JOIN teams t ON a.team_id = t.id
JOIN disciplines d ON fs.discipline_id = d.id
JOIN age_groups ag ON fs.age_group_id = ag.id
WHERE fs.athlete_id IS NOT NULL
ORDER BY fs.place;

COMMENT ON VIEW v_discipline_standings IS 'Стендинг по каждой дисциплине';


-- 5.3 История изменений результата
CREATE OR REPLACE VIEW v_result_history AS
SELECT 
    r.id AS result_id,
    a.id AS athlete_id,
    a.last_name || ' ' || a.first_name AS athlete_name,
    d.name AS discipline_name,
    ag.name AS age_group_name,
    al.action,
    al.field_name,
    al.old_value,
    al.new_value,
    al.changed_by,
    al.changed_at,
    al.reason
FROM result_audit_logs al
JOIN results r ON al.result_id = r.id
JOIN entries e ON r.entry_id = e.id
JOIN athletes a ON e.athlete_id = a.id
JOIN disciplines d ON e.discipline_id = d.id
JOIN age_groups ag ON a.age_group_id = ag.id
ORDER BY al.changed_at DESC;

COMMENT ON VIEW v_result_history IS 'История всех изменений результатов';


-- ============================================================================
-- 6. ФУНКЦИИ И ТРИГГЕРЫ
-- ============================================================================

-- 6.1 Функция для автоматического логирования изменений
CREATE OR REPLACE FUNCTION log_result_changes()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        -- Логируем только если изменилось время, статус или очки
        IF OLD.time_ms IS DISTINCT FROM NEW.time_ms THEN
            INSERT INTO result_audit_logs (
                result_id, action, field_name, old_value, new_value, changed_at
            ) VALUES (
                NEW.id, 'updated', 'time_ms', 
                OLD.time_ms::TEXT, NEW.time_ms::TEXT, NOW()
            );
        END IF;
        
        IF OLD.status IS DISTINCT FROM NEW.status THEN
            INSERT INTO result_audit_logs (
                result_id, action, field_name, old_value, new_value, changed_at
            ) VALUES (
                NEW.id, 'updated', 'status',
                OLD.status::TEXT, NEW.status::TEXT, NOW()
            );
        END IF;
        
        IF OLD.place IS DISTINCT FROM NEW.place THEN
            INSERT INTO result_audit_logs (
                result_id, action, field_name, old_value, new_value, changed_at
            ) VALUES (
                NEW.id, 'updated', 'place',
                OLD.place::TEXT, NEW.place::TEXT, NOW()
            );
        END IF;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Триггер
CREATE TRIGGER tg_result_changes
AFTER UPDATE ON results
FOR EACH ROW
EXECUTE FUNCTION log_result_changes();

COMMENT ON FUNCTION log_result_changes() IS 'Автоматически логирует изменения результатов';


-- ============================================================================
-- 7. ИНДЕКСЫ ДЛЯ ОПТИМИЗАЦИИ ЗАПРОСОВ
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_results_entry_time ON results(entry_id, time_ms);
CREATE INDEX IF NOT EXISTS idx_results_status_place ON results(status, place) 
    WHERE status = 'ok' AND place IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_final_standings_tournament_discipline 
    ON final_standings(tournament_id, discipline_id, age_group_id);

-- ============================================================================
-- КОНЕЦ ФАЙЛА
-- ============================================================================
