CREATE TABLE IF NOT EXISTS public.series (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    publisher TEXT,
    status TEXT NOT NULL DEFAULT 'ongoing'
        CHECK (status IN ('ongoing', 'completed', 'hiatus')),
    total_volumes_vf INTEGER CHECK (total_volumes_vf IS NULL OR total_volumes_vf >= 0),
    cover_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.volumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    series_id UUID NOT NULL REFERENCES public.series(id) ON DELETE CASCADE,
    volume_number INTEGER NOT NULL CHECK (volume_number > 0),
    isbn TEXT UNIQUE,
    status TEXT NOT NULL DEFAULT 'owned'
        CHECK (status IN ('owned', 'wishlist', 'ordered')),
    is_read BOOLEAN NOT NULL DEFAULT false,
    purchase_price NUMERIC(5, 2) CHECK (purchase_price IS NULL OR purchase_price >= 0),
    retail_price NUMERIC(5, 2) CHECK (retail_price IS NULL OR retail_price >= 0),
    loaned_to TEXT,
    loaned_at DATE,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT volumes_series_volume_unique UNIQUE (series_id, volume_number)
);

CREATE TABLE IF NOT EXISTS public.release_alerts_sent (
    item_url TEXT PRIMARY KEY,
    series_id UUID NOT NULL REFERENCES public.series(id) ON DELETE CASCADE,
    item_title TEXT NOT NULL,
    sent_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION public.sync_max_volume()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $$
BEGIN
    UPDATE public.series
       SET total_volumes_vf = GREATEST(COALESCE(total_volumes_vf, 0), NEW.volume_number)
     WHERE id = NEW.series_id;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_sync_max_volume ON public.volumes;
CREATE TRIGGER trg_sync_max_volume
AFTER INSERT OR UPDATE ON public.volumes
FOR EACH ROW
EXECUTE FUNCTION public.sync_max_volume();

CREATE OR REPLACE VIEW public.collection_summary AS
SELECT
    s.id AS series_id,
    s.title,
    s.publisher,
    s.status AS series_status,
    s.total_volumes_vf,
    s.cover_url,
    COUNT(v.id) FILTER (WHERE v.status = 'owned')::INTEGER AS owned_count,
    COUNT(v.id) FILTER (WHERE v.status = 'owned' AND v.is_read)::INTEGER AS read_count,
    COALESCE(SUM(v.purchase_price) FILTER (WHERE v.status = 'owned'), 0)::NUMERIC(12, 2) AS total_spent,
    COALESCE(SUM(v.retail_price) FILTER (WHERE v.status = 'owned'), 0)::NUMERIC(12, 2) AS total_value
FROM public.series AS s
LEFT JOIN public.volumes AS v ON v.series_id = s.id
GROUP BY s.id, s.title, s.publisher, s.status, s.total_volumes_vf, s.cover_url;

CREATE OR REPLACE VIEW public.missing_volumes AS
WITH owned_max AS (
    SELECT series_id, MAX(volume_number) AS max_owned
    FROM public.volumes
    WHERE status = 'owned'
    GROUP BY series_id
)
SELECT
    s.id AS series_id,
    s.title,
    n.volume_number,
    CASE
        WHEN n.volume_number < COALESCE(owned_max.max_owned, 0) THEN 'gap'
        ELSE 'catching_up'
    END AS missing_type
FROM public.series AS s
LEFT JOIN owned_max ON owned_max.series_id = s.id
CROSS JOIN LATERAL generate_series(
    1,
    GREATEST(COALESCE(s.total_volumes_vf, 0), COALESCE(owned_max.max_owned, 0))
) AS n(volume_number)
WHERE NOT EXISTS (
    SELECT 1
    FROM public.volumes AS existing
    WHERE existing.series_id = s.id
      AND existing.volume_number = n.volume_number
);

CREATE OR REPLACE VIEW public.shopping_list_compact AS
SELECT
    missing.series_id,
    missing.title,
    STRING_AGG(missing.volume_number::TEXT, ', ' ORDER BY missing.volume_number) AS missing_numbers,
    COUNT(*)::INTEGER AS missing_count,
    (COUNT(*) * COALESCE(prices.average_retail_price, 0))::NUMERIC(12, 2) AS estimated_cost
FROM public.missing_volumes AS missing
LEFT JOIN LATERAL (
    SELECT AVG(v.retail_price) AS average_retail_price
    FROM public.volumes AS v
    WHERE v.series_id = missing.series_id
      AND v.retail_price IS NOT NULL
) AS prices ON true
GROUP BY missing.series_id, missing.title, prices.average_retail_price;

ALTER VIEW public.collection_summary SET (security_invoker = true);
ALTER VIEW public.missing_volumes SET (security_invoker = true);
ALTER VIEW public.shopping_list_compact SET (security_invoker = true);

ALTER TABLE public.series ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.volumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.release_alerts_sent ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Authenticated users can manage series" ON public.series;
CREATE POLICY "Authenticated users can manage series"
    ON public.series FOR ALL TO authenticated
    USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "Authenticated users can manage volumes" ON public.volumes;
CREATE POLICY "Authenticated users can manage volumes"
    ON public.volumes FOR ALL TO authenticated
    USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "Authenticated users can manage release alerts" ON public.release_alerts_sent;
CREATE POLICY "Authenticated users can manage release alerts"
    ON public.release_alerts_sent FOR ALL TO authenticated
    USING (true) WITH CHECK (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.series TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.volumes TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.release_alerts_sent TO authenticated;
GRANT SELECT ON public.collection_summary TO authenticated;
GRANT SELECT ON public.missing_volumes TO authenticated;
GRANT SELECT ON public.shopping_list_compact TO authenticated;
