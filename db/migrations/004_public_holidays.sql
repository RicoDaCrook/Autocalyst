-- Migration 004: Public Holidays (DACH Region)
-- Compliance: CR-006 (Business-Hours Filter: Mo-Fr 08:00-18:00, keine Feiertage)
-- Referenced in: compliance-policies.md, epic-05

CREATE TABLE IF NOT EXISTS public_holidays (
    -- Date & Region
    holiday_date DATE NOT NULL,
    bundesland VARCHAR(16) NOT NULL CHECK (bundesland IN (
        'DE-BW', -- Baden-Württemberg
        'DE-BY', -- Bayern
        'DE-BE', -- Berlin
        'DE-BB', -- Brandenburg
        'DE-HB', -- Bremen
        'DE-HH', -- Hamburg
        'DE-HE', -- Hessen
        'DE-MV', -- Mecklenburg-Vorpommern
        'DE-NI', -- Niedersachsen
        'DE-NW', -- Nordrhein-Westfalen
        'DE-RP', -- Rheinland-Pfalz
        'DE-SL', -- Saarland
        'DE-SN', -- Sachsen
        'DE-ST', -- Sachsen-Anhalt
        'DE-SH', -- Schleswig-Holstein
        'DE-TH', -- Thüringen
        'AT',    -- Austria (national)
        'CH'     -- Switzerland (national, canton-specific excluded for MVP)
    )),

    -- Holiday Metadata
    holiday_name VARCHAR(128) NOT NULL,
    is_national BOOLEAN DEFAULT false, -- True if applies to all Bundesländer/country

    -- Primary Key
    PRIMARY KEY (holiday_date, bundesland)
);

-- Indexes

-- Fast lookup for business-hours filter (Lead Queue checks: is_public_holiday(date, bundesland))
CREATE INDEX idx_holidays_date_bundesland ON public_holidays(holiday_date, bundesland);

-- Yearly holiday range queries (e.g., load all 2025 holidays at service startup)
CREATE INDEX idx_holidays_date ON public_holidays(holiday_date);

-- National holidays lookup (common path for DE/AT/CH-wide checks)
CREATE INDEX idx_holidays_national ON public_holidays(is_national) WHERE is_national = true;

-- Comment
COMMENT ON TABLE public_holidays IS 'Public holidays for DACH region (DE/AT/CH) - used for CR-006 business-hours filtering';
COMMENT ON COLUMN public_holidays.bundesland IS 'ISO 3166-2 subdivision code (DE-BW, DE-BY, ..., AT, CH)';
COMMENT ON COLUMN public_holidays.is_national IS 'True if holiday applies nationwide (e.g., Neujahr, Weihnachten)';

-- Grant permissions
GRANT SELECT ON public_holidays TO service_role; -- Read-only (data seeded via migration)
GRANT SELECT ON public_holidays TO analytics_role;

-- Seed Data: 2025 German National Holidays (Example)
INSERT INTO public_holidays (holiday_date, bundesland, holiday_name, is_national) VALUES
-- National holidays (all Bundesländer)
('2025-01-01', 'DE-BW', 'Neujahr', true),
('2025-01-01', 'DE-BY', 'Neujahr', true),
('2025-01-01', 'DE-BE', 'Neujahr', true),
('2025-01-01', 'DE-BB', 'Neujahr', true),
('2025-01-01', 'DE-HB', 'Neujahr', true),
('2025-01-01', 'DE-HH', 'Neujahr', true),
('2025-01-01', 'DE-HE', 'Neujahr', true),
('2025-01-01', 'DE-MV', 'Neujahr', true),
('2025-01-01', 'DE-NI', 'Neujahr', true),
('2025-01-01', 'DE-NW', 'Neujahr', true),
('2025-01-01', 'DE-RP', 'Neujahr', true),
('2025-01-01', 'DE-SL', 'Neujahr', true),
('2025-01-01', 'DE-SN', 'Neujahr', true),
('2025-01-01', 'DE-ST', 'Neujahr', true),
('2025-01-01', 'DE-SH', 'Neujahr', true),
('2025-01-01', 'DE-TH', 'Neujahr', true),

('2025-04-18', 'DE-BW', 'Karfreitag', true),
('2025-04-18', 'DE-BY', 'Karfreitag', true),
('2025-04-18', 'DE-BE', 'Karfreitag', true),
('2025-04-18', 'DE-BB', 'Karfreitag', true),
('2025-04-18', 'DE-HB', 'Karfreitag', true),
('2025-04-18', 'DE-HH', 'Karfreitag', true),
('2025-04-18', 'DE-HE', 'Karfreitag', true),
('2025-04-18', 'DE-MV', 'Karfreitag', true),
('2025-04-18', 'DE-NI', 'Karfreitag', true),
('2025-04-18', 'DE-NW', 'Karfreitag', true),
('2025-04-18', 'DE-RP', 'Karfreitag', true),
('2025-04-18', 'DE-SL', 'Karfreitag', true),
('2025-04-18', 'DE-SN', 'Karfreitag', true),
('2025-04-18', 'DE-ST', 'Karfreitag', true),
('2025-04-18', 'DE-SH', 'Karfreitag', true),
('2025-04-18', 'DE-TH', 'Karfreitag', true),

('2025-04-21', 'DE-BW', 'Ostermontag', true),
('2025-04-21', 'DE-BY', 'Ostermontag', true),
('2025-04-21', 'DE-BE', 'Ostermontag', true),
('2025-04-21', 'DE-BB', 'Ostermontag', true),
('2025-04-21', 'DE-HB', 'Ostermontag', true),
('2025-04-21', 'DE-HH', 'Ostermontag', true),
('2025-04-21', 'DE-HE', 'Ostermontag', true),
('2025-04-21', 'DE-MV', 'Ostermontag', true),
('2025-04-21', 'DE-NI', 'Ostermontag', true),
('2025-04-21', 'DE-NW', 'Ostermontag', true),
('2025-04-21', 'DE-RP', 'Ostermontag', true),
('2025-04-21', 'DE-SL', 'Ostermontag', true),
('2025-04-21', 'DE-SN', 'Ostermontag', true),
('2025-04-21', 'DE-ST', 'Ostermontag', true),
('2025-04-21', 'DE-SH', 'Ostermontag', true),
('2025-04-21', 'DE-TH', 'Ostermontag', true),

('2025-05-01', 'DE-BW', 'Tag der Arbeit', true),
('2025-05-01', 'DE-BY', 'Tag der Arbeit', true),
('2025-05-01', 'DE-BE', 'Tag der Arbeit', true),
('2025-05-01', 'DE-BB', 'Tag der Arbeit', true),
('2025-05-01', 'DE-HB', 'Tag der Arbeit', true),
('2025-05-01', 'DE-HH', 'Tag der Arbeit', true),
('2025-05-01', 'DE-HE', 'Tag der Arbeit', true),
('2025-05-01', 'DE-MV', 'Tag der Arbeit', true),
('2025-05-01', 'DE-NI', 'Tag der Arbeit', true),
('2025-05-01', 'DE-NW', 'Tag der Arbeit', true),
('2025-05-01', 'DE-RP', 'Tag der Arbeit', true),
('2025-05-01', 'DE-SL', 'Tag der Arbeit', true),
('2025-05-01', 'DE-SN', 'Tag der Arbeit', true),
('2025-05-01', 'DE-ST', 'Tag der Arbeit', true),
('2025-05-01', 'DE-SH', 'Tag der Arbeit', true),
('2025-05-01', 'DE-TH', 'Tag der Arbeit', true),

('2025-05-29', 'DE-BW', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-BY', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-BE', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-BB', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-HB', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-HH', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-HE', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-MV', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-NI', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-NW', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-RP', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-SL', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-SN', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-ST', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-SH', 'Christi Himmelfahrt', true),
('2025-05-29', 'DE-TH', 'Christi Himmelfahrt', true),

('2025-06-09', 'DE-BW', 'Pfingstmontag', true),
('2025-06-09', 'DE-BY', 'Pfingstmontag', true),
('2025-06-09', 'DE-BE', 'Pfingstmontag', true),
('2025-06-09', 'DE-BB', 'Pfingstmontag', true),
('2025-06-09', 'DE-HB', 'Pfingstmontag', true),
('2025-06-09', 'DE-HH', 'Pfingstmontag', true),
('2025-06-09', 'DE-HE', 'Pfingstmontag', true),
('2025-06-09', 'DE-MV', 'Pfingstmontag', true),
('2025-06-09', 'DE-NI', 'Pfingstmontag', true),
('2025-06-09', 'DE-NW', 'Pfingstmontag', true),
('2025-06-09', 'DE-RP', 'Pfingstmontag', true),
('2025-06-09', 'DE-SL', 'Pfingstmontag', true),
('2025-06-09', 'DE-SN', 'Pfingstmontag', true),
('2025-06-09', 'DE-ST', 'Pfingstmontag', true),
('2025-06-09', 'DE-SH', 'Pfingstmontag', true),
('2025-06-09', 'DE-TH', 'Pfingstmontag', true),

('2025-10-03', 'DE-BW', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-BY', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-BE', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-BB', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-HB', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-HH', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-HE', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-MV', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-NI', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-NW', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-RP', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-SL', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-SN', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-ST', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-SH', 'Tag der Deutschen Einheit', true),
('2025-10-03', 'DE-TH', 'Tag der Deutschen Einheit', true),

('2025-12-25', 'DE-BW', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-BY', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-BE', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-BB', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-HB', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-HH', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-HE', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-MV', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-NI', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-NW', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-RP', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-SL', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-SN', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-ST', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-SH', '1. Weihnachtsfeiertag', true),
('2025-12-25', 'DE-TH', '1. Weihnachtsfeiertag', true),

('2025-12-26', 'DE-BW', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-BY', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-BE', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-BB', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-HB', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-HH', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-HE', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-MV', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-NI', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-NW', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-RP', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-SL', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-SN', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-ST', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-SH', '2. Weihnachtsfeiertag', true),
('2025-12-26', 'DE-TH', '2. Weihnachtsfeiertag', true)

ON CONFLICT (holiday_date, bundesland) DO NOTHING;

-- Note: Austria and Switzerland holidays can be added similarly
-- For MVP, only German national holidays are seeded
