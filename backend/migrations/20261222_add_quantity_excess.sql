-- Apply manually before deploying the backend code that reads quantity_excess.
ALTER TABLE public.daily_food_entries
ADD COLUMN IF NOT EXISTS quantity_excess DOUBLE PRECISION
NOT NULL DEFAULT 0
CHECK (quantity_excess >= 0);
