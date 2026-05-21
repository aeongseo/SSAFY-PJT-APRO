--
-- PostgreSQL database dump
--

\restrict 5mIe6yoBrASBdIDckAHhz3ahb8F5joK3ww0xhIHS0nZbuasmI4qKRMY4gVlFCeV

-- Dumped from database version 16.13 (Ubuntu 16.13-1.pgdg22.04+1)
-- Dumped by pg_dump version 16.13 (Ubuntu 16.13-1.pgdg22.04+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: timescaledb; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS timescaledb WITH SCHEMA public;


--
-- Name: EXTENSION timescaledb; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION timescaledb IS 'Enables scalable inserts and complex queries for time-series data (Community Edition)';


--
-- Name: timescaledb_toolkit; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS timescaledb_toolkit WITH SCHEMA public;


--
-- Name: EXTENSION timescaledb_toolkit; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION timescaledb_toolkit IS 'Library of analytical hyperfunctions, time-series pipelining, and other SQL utilities';


--
-- Name: destination; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.destination AS ENUM (
    'entry',
    'slot',
    'exit',
    'standby'
);


ALTER TYPE public.destination OWNER TO apro;

--
-- Name: emergency_reason; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.emergency_reason AS ENUM (
    'sensor_error',
    'pair_disconnected',
    'alignment_failed',
    'apriltag_timeout',
    'path_deviation',
    'manual_stop'
);


ALTER TYPE public.emergency_reason OWNER TO apro;

--
-- Name: entry_status; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.entry_status AS ENUM (
    'confirmed',
    'rejected'
);


ALTER TYPE public.entry_status OWNER TO apro;

--
-- Name: parking_status; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.parking_status AS ENUM (
    'unassigned',
    'assigned',
    'parked',
    'retrieve_requested',
    'retrieved'
);


ALTER TYPE public.parking_status OWNER TO apro;

--
-- Name: robot_role; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.robot_role AS ENUM (
    'leader',
    'follower'
);


ALTER TYPE public.robot_role OWNER TO apro;

--
-- Name: robot_status; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.robot_status AS ENUM (
    'idle',
    'moving',
    'moving_done',
    'lifting',
    'lifting_done',
    'lowering',
    'lowering_done',
    'estop',
    'offline'
);


ALTER TYPE public.robot_status OWNER TO apro;

--
-- Name: slot_status; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.slot_status AS ENUM (
    'available',
    'occupied',
    'reserved'
);


ALTER TYPE public.slot_status OWNER TO apro;

--
-- Name: task_status; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.task_status AS ENUM (
    'pending',
    'in_progress',
    'done',
    'cancelled'
);


ALTER TYPE public.task_status OWNER TO apro;

--
-- Name: task_type; Type: TYPE; Schema: public; Owner: apro
--

CREATE TYPE public.task_type AS ENUM (
    'move',
    'lift',
    'lower'
);


ALTER TYPE public.task_type OWNER TO apro;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: robot_location_log; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.robot_location_log (
    "time" timestamp with time zone NOT NULL,
    robot_id integer NOT NULL,
    pos_x double precision NOT NULL,
    pos_y double precision NOT NULL,
    heading double precision NOT NULL
);


ALTER TABLE public.robot_location_log OWNER TO apro;

--
-- Name: _hyper_1_7_chunk; Type: TABLE; Schema: _timescaledb_internal; Owner: apro
--

CREATE TABLE _timescaledb_internal._hyper_1_7_chunk (
    CONSTRAINT constraint_7 CHECK ((("time" >= '2026-05-21 00:00:00+00'::timestamp with time zone) AND ("time" < '2026-05-28 00:00:00+00'::timestamp with time zone)))
)
INHERITS (public.robot_location_log);


ALTER TABLE _timescaledb_internal._hyper_1_7_chunk OWNER TO apro;

--
-- Name: robot_status_log; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.robot_status_log (
    "time" timestamp with time zone NOT NULL,
    robot_id integer NOT NULL,
    status character varying(20) NOT NULL,
    task_id integer
);


ALTER TABLE public.robot_status_log OWNER TO apro;

--
-- Name: _hyper_2_3_chunk; Type: TABLE; Schema: _timescaledb_internal; Owner: apro
--

CREATE TABLE _timescaledb_internal._hyper_2_3_chunk (
    CONSTRAINT constraint_3 CHECK ((("time" >= '2026-05-21 00:00:00+00'::timestamp with time zone) AND ("time" < '2026-05-28 00:00:00+00'::timestamp with time zone)))
)
INHERITS (public.robot_status_log);


ALTER TABLE _timescaledb_internal._hyper_2_3_chunk OWNER TO apro;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO apro;

--
-- Name: apriltag; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.apriltag (
    id integer NOT NULL,
    pos_x double precision NOT NULL,
    pos_y double precision NOT NULL,
    zone character varying(20)
);


ALTER TABLE public.apriltag OWNER TO apro;

--
-- Name: apriltag_id_seq; Type: SEQUENCE; Schema: public; Owner: apro
--

CREATE SEQUENCE public.apriltag_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.apriltag_id_seq OWNER TO apro;

--
-- Name: apriltag_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: apro
--

ALTER SEQUENCE public.apriltag_id_seq OWNED BY public.apriltag.id;


--
-- Name: emergency_log; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.emergency_log (
    id integer NOT NULL,
    robot_id integer NOT NULL,
    task_id integer,
    reason public.emergency_reason NOT NULL,
    description text,
    occurred_at timestamp with time zone DEFAULT now(),
    resolved_at timestamp with time zone
);


ALTER TABLE public.emergency_log OWNER TO apro;

--
-- Name: emergency_log_id_seq; Type: SEQUENCE; Schema: public; Owner: apro
--

CREATE SEQUENCE public.emergency_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.emergency_log_id_seq OWNER TO apro;

--
-- Name: emergency_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: apro
--

ALTER SEQUENCE public.emergency_log_id_seq OWNED BY public.emergency_log.id;


--
-- Name: parking_record; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.parking_record (
    id integer NOT NULL,
    license_plate character varying(20) NOT NULL,
    slot_id integer,
    entry_time timestamp with time zone DEFAULT now(),
    exit_time timestamp with time zone,
    entry_status public.entry_status,
    parking_status public.parking_status NOT NULL
);


ALTER TABLE public.parking_record OWNER TO apro;

--
-- Name: parking_record_id_seq; Type: SEQUENCE; Schema: public; Owner: apro
--

CREATE SEQUENCE public.parking_record_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.parking_record_id_seq OWNER TO apro;

--
-- Name: parking_record_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: apro
--

ALTER SEQUENCE public.parking_record_id_seq OWNED BY public.parking_record.id;


--
-- Name: parking_slot; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.parking_slot (
    id integer NOT NULL,
    slot_code character varying(20) NOT NULL,
    apriltag_id integer,
    status public.slot_status NOT NULL
);


ALTER TABLE public.parking_slot OWNER TO apro;

--
-- Name: parking_slot_id_seq; Type: SEQUENCE; Schema: public; Owner: apro
--

CREATE SEQUENCE public.parking_slot_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.parking_slot_id_seq OWNER TO apro;

--
-- Name: parking_slot_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: apro
--

ALTER SEQUENCE public.parking_slot_id_seq OWNED BY public.parking_slot.id;


--
-- Name: robot; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.robot (
    id integer NOT NULL,
    robot_code character varying(50) NOT NULL,
    status public.robot_status NOT NULL,
    current_node_id integer,
    pair_id integer,
    robot_role public.robot_role DEFAULT 'leader'::public.robot_role NOT NULL
);


ALTER TABLE public.robot OWNER TO apro;

--
-- Name: robot_id_seq; Type: SEQUENCE; Schema: public; Owner: apro
--

CREATE SEQUENCE public.robot_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.robot_id_seq OWNER TO apro;

--
-- Name: robot_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: apro
--

ALTER SEQUENCE public.robot_id_seq OWNED BY public.robot.id;


--
-- Name: robot_task; Type: TABLE; Schema: public; Owner: apro
--

CREATE TABLE public.robot_task (
    id integer NOT NULL,
    robot_id integer NOT NULL,
    record_id integer,
    task_type public.task_type NOT NULL,
    destination public.destination,
    seq integer NOT NULL,
    path json,
    status public.task_status,
    order_id character varying(36),
    order_update_id integer NOT NULL,
    started_at timestamp with time zone,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.robot_task OWNER TO apro;

--
-- Name: robot_task_id_seq; Type: SEQUENCE; Schema: public; Owner: apro
--

CREATE SEQUENCE public.robot_task_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.robot_task_id_seq OWNER TO apro;

--
-- Name: robot_task_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: apro
--

ALTER SEQUENCE public.robot_task_id_seq OWNED BY public.robot_task.id;


--
-- Name: apriltag id; Type: DEFAULT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.apriltag ALTER COLUMN id SET DEFAULT nextval('public.apriltag_id_seq'::regclass);


--
-- Name: emergency_log id; Type: DEFAULT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.emergency_log ALTER COLUMN id SET DEFAULT nextval('public.emergency_log_id_seq'::regclass);


--
-- Name: parking_record id; Type: DEFAULT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.parking_record ALTER COLUMN id SET DEFAULT nextval('public.parking_record_id_seq'::regclass);


--
-- Name: parking_slot id; Type: DEFAULT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.parking_slot ALTER COLUMN id SET DEFAULT nextval('public.parking_slot_id_seq'::regclass);


--
-- Name: robot id; Type: DEFAULT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot ALTER COLUMN id SET DEFAULT nextval('public.robot_id_seq'::regclass);


--
-- Name: robot_task id; Type: DEFAULT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_task ALTER COLUMN id SET DEFAULT nextval('public.robot_task_id_seq'::regclass);


--
-- Data for Name: hypertable; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.hypertable (id, schema_name, table_name, associated_schema_name, associated_table_prefix, num_dimensions, chunk_sizing_func_schema, chunk_sizing_func_name, chunk_target_size, compression_state, compressed_hypertable_id, status) FROM stdin;
1	public	robot_location_log	_timescaledb_internal	_hyper_1	1	_timescaledb_functions	calculate_chunk_interval	0	0	\N	0
2	public	robot_status_log	_timescaledb_internal	_hyper_2	1	_timescaledb_functions	calculate_chunk_interval	0	0	\N	0
\.


--
-- Data for Name: bgw_job; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.bgw_job (id, application_name, schedule_interval, max_runtime, max_retries, retry_period, proc_schema, proc_name, owner, scheduled, fixed_schedule, initial_start, hypertable_id, config, check_schema, check_name, timezone) FROM stdin;
1000	Retention Policy [1000]	1 day	00:05:00	-1	00:05:00	_timescaledb_functions	policy_retention	apro	t	f	\N	1	{"drop_after": "30 days", "hypertable_id": 1}	_timescaledb_functions	policy_retention_check	\N
1001	Retention Policy [1001]	1 day	00:05:00	-1	00:05:00	_timescaledb_functions	policy_retention	apro	t	f	\N	2	{"drop_after": "90 days", "hypertable_id": 2}	_timescaledb_functions	policy_retention_check	\N
\.


--
-- Data for Name: chunk; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.chunk (id, hypertable_id, schema_name, table_name, compressed_chunk_id, status, osm_chunk, creation_time) FROM stdin;
3	2	_timescaledb_internal	_hyper_2_3_chunk	\N	0	f	2026-05-21 00:16:54.699011+00
7	1	_timescaledb_internal	_hyper_1_7_chunk	\N	0	f	2026-05-21 00:57:12.112569+00
\.


--
-- Data for Name: chunk_column_stats; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.chunk_column_stats (id, hypertable_id, chunk_id, column_name, range_start, range_end, valid) FROM stdin;
\.


--
-- Data for Name: dimension; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.dimension (id, hypertable_id, column_name, column_type, aligned, num_slices, partitioning_func_schema, partitioning_func, interval_length, compress_interval_length, integer_now_func_schema, integer_now_func) FROM stdin;
1	1	time	timestamp with time zone	t	\N	\N	\N	604800000000	\N	\N	\N
2	2	time	timestamp with time zone	t	\N	\N	\N	604800000000	\N	\N	\N
\.


--
-- Data for Name: dimension_slice; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.dimension_slice (id, dimension_id, range_start, range_end) FROM stdin;
3	2	1779321600000000	1779926400000000
7	1	1779321600000000	1779926400000000
\.


--
-- Data for Name: chunk_constraint; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.chunk_constraint (chunk_id, dimension_slice_id, constraint_name, hypertable_constraint_name) FROM stdin;
3	3	constraint_3	\N
3	\N	3_5_robot_status_log_pkey	robot_status_log_pkey
3	\N	3_6_robot_status_log_robot_id_fkey	robot_status_log_robot_id_fkey
3	\N	3_7_robot_status_log_task_id_fkey	robot_status_log_task_id_fkey
7	7	constraint_7	\N
7	\N	7_14_robot_location_log_pkey	robot_location_log_pkey
7	\N	7_15_robot_location_log_robot_id_fkey	robot_location_log_robot_id_fkey
\.


--
-- Data for Name: compression_chunk_size; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.compression_chunk_size (chunk_id, compressed_chunk_id, uncompressed_heap_size, uncompressed_toast_size, uncompressed_index_size, compressed_heap_size, compressed_toast_size, compressed_index_size, numrows_pre_compression, numrows_post_compression, numrows_frozen_immediately) FROM stdin;
\.


--
-- Data for Name: compression_settings; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.compression_settings (relid, compress_relid, segmentby, orderby, orderby_desc, orderby_nullsfirst, index) FROM stdin;
\.


--
-- Data for Name: continuous_agg; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_agg (mat_hypertable_id, raw_hypertable_id, parent_mat_hypertable_id, user_view_schema, user_view_name, partial_view_schema, partial_view_name, direct_view_schema, direct_view_name, materialized_only) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_bucket_function; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_bucket_function (mat_hypertable_id, bucket_func, bucket_width, bucket_origin, bucket_offset, bucket_timezone, bucket_fixed_width) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_hypertable_invalidation_log; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_hypertable_invalidation_log (hypertable_id, lowest_modified_value, greatest_modified_value) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_invalidation_threshold; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_invalidation_threshold (hypertable_id, watermark) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_jobs_refresh_ranges; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_jobs_refresh_ranges (materialization_id, start_range, end_range, pid, job_id, created_at) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_materialization_invalidation_log; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_materialization_invalidation_log (materialization_id, lowest_modified_value, greatest_modified_value) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_materialization_ranges; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_materialization_ranges (materialization_id, lowest_modified_value, greatest_modified_value) FROM stdin;
\.


--
-- Data for Name: continuous_aggs_watermark; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.continuous_aggs_watermark (mat_hypertable_id, watermark) FROM stdin;
\.


--
-- Data for Name: metadata; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.metadata (key, value, include_in_telemetry) FROM stdin;
install_timestamp	2026-05-21 00:16:45.40034+00	t
timescaledb_version	2.27.0	f
\.


--
-- Data for Name: tablespace; Type: TABLE DATA; Schema: _timescaledb_catalog; Owner: apro
--

COPY _timescaledb_catalog.tablespace (id, hypertable_id, tablespace_name) FROM stdin;
\.


--
-- Data for Name: _hyper_1_7_chunk; Type: TABLE DATA; Schema: _timescaledb_internal; Owner: apro
--

COPY _timescaledb_internal._hyper_1_7_chunk ("time", robot_id, pos_x, pos_y, heading) FROM stdin;
2026-05-21 00:57:07.11169+00	1	0	0	0
2026-05-21 00:57:07.11169+00	2	0	0	0
2026-05-21 00:51:25.911+00	1	0.18184869644592452	0.008471052680563404	0.03640870154177908
2026-05-21 00:51:25.911+00	2	-0.2655389014209468	-0.007370443752360469	0.016059406139852163
\.


--
-- Data for Name: _hyper_2_3_chunk; Type: TABLE DATA; Schema: _timescaledb_internal; Owner: apro
--

COPY _timescaledb_internal._hyper_2_3_chunk ("time", robot_id, status, task_id) FROM stdin;
2026-05-21 00:57:12.180192+00	1	offline	\N
2026-05-21 00:57:12.18745+00	2	offline	\N
\.


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.alembic_version (version_num) FROM stdin;
b8c9d0e1f2a3
\.


--
-- Data for Name: apriltag; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.apriltag (id, pos_x, pos_y, zone) FROM stdin;
10	-4.575	0.875	slot
11	-4.075	0.875	slot
12	-3.575	0.875	slot
13	-3.075	0.875	slot
14	-2.575	0.875	slot
15	-2.075	0.875	slot
1	-1.575	0.875	slot
22	-4.575	-0.875	slot
23	-4.075	-0.875	slot
24	-3.575	-0.875	slot
25	-3.075	-0.875	slot
26	-2.575	-0.875	slot
27	-2.075	-0.875	slot
7	-1.575	-0.875	slot
28	-4.575	-1.725	slot
29	-4.075	-1.725	slot
30	-3.575	-1.725	slot
31	-3.075	-1.725	slot
32	-2.575	-1.725	slot
33	-2.075	-1.725	slot
34	-1.575	-1.725	slot
42	-4.575	-3.475	slot
43	-4.075	-3.475	slot
44	-3.575	-3.475	slot
45	-3.075	-3.475	slot
46	-2.575	-3.475	slot
47	-2.075	-3.475	slot
48	-1.575	-3.475	slot
16	-4.575	0	\N
17	-4.075	0	\N
18	-3.575	0	\N
19	-3.075	0	\N
20	-2.575	0	\N
21	-2.075	0	\N
4	-1.575	0	\N
35	-4.575	-2.6	\N
36	-4.075	-2.6	\N
37	-3.575	-2.6	\N
38	-3.075	-2.6	\N
39	-2.575	-2.6	\N
40	-2.075	-2.6	\N
41	-1.575	-2.6	\N
2	-0.875	0.875	\N
5	-0.875	0	\N
8	-0.875	-0.875	\N
50	-0.875	-1.725	\N
49	-0.875	-2.6	\N
51	-0.875	-3.475	\N
3	0	0.875	entry
6	0	0	standby
9	0	-0.875	exit
\.


--
-- Data for Name: emergency_log; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.emergency_log (id, robot_id, task_id, reason, description, occurred_at, resolved_at) FROM stdin;
1	1	\N	manual_stop	운영자 수동 E-stop — 해제됨	2026-05-15 10:56:00+00	2026-05-15 11:25:00+00
2	2	\N	apriltag_timeout	AprilTag 인식 타임아웃 — 자동 복구	2026-04-24 06:45:00+00	2026-04-24 07:15:00+00
3	1	\N	apriltag_timeout	AprilTag 인식 타임아웃 — 자동 복구	2026-05-12 13:09:00+00	2026-05-12 13:48:00+00
4	1	\N	manual_stop	운영자 수동 E-stop — 해제됨	2026-04-22 16:53:00+00	2026-04-22 16:58:00+00
5	2	\N	path_deviation	경로 이탈 감지 — 재계산 후 복구	2026-05-01 12:03:00+00	2026-05-01 12:36:00+00
6	2	\N	path_deviation	경로 이탈 감지 — 재계산 후 복구	2026-05-17 13:58:00+00	2026-05-17 14:28:00+00
7	2	\N	path_deviation	경로 이탈 감지 — 재계산 후 복구	2026-05-10 08:31:00+00	2026-05-10 08:42:00+00
8	1	\N	manual_stop	운영자 수동 E-stop — 해제됨	2026-05-12 17:39:00+00	2026-05-12 18:07:00+00
9	2	\N	sensor_error	라이다 일시 오류 — 자동 복구	2026-05-12 16:48:00+00	2026-05-12 17:22:00+00
10	2	\N	path_deviation	경로 이탈 감지 — 재계산 후 복구	2026-05-06 21:17:00+00	2026-05-06 21:27:00+00
11	2	\N	sensor_error	라이다 일시 오류 — 자동 복구	2026-04-28 11:57:00+00	2026-04-28 12:04:00+00
12	2	\N	apriltag_timeout	AprilTag 인식 타임아웃 — 자동 복구	2026-05-10 17:24:00+00	2026-05-10 17:43:00+00
13	2	\N	manual_stop	운영자 수동 E-stop — 해제됨	2026-05-18 17:16:00+00	2026-05-18 17:21:00+00
14	2	\N	manual_stop	운영자 수동 E-stop — 해제됨	2026-05-06 14:17:00+00	2026-05-06 15:00:00+00
15	2	\N	sensor_error	라이다 일시 오류 — 자동 복구	2026-05-18 19:29:00+00	2026-05-18 20:10:00+00
\.


--
-- Data for Name: parking_record; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.parking_record (id, license_plate, slot_id, entry_time, exit_time, entry_status, parking_status) FROM stdin;
1	35허0001	5	2026-04-21 21:42:32+00	2026-04-22 02:28:32+00	confirmed	retrieved
2	78카0002	6	2026-04-21 00:55:38+00	2026-04-21 07:27:38+00	confirmed	retrieved
3	69허0003	25	2026-04-21 08:58:27+00	2026-04-21 13:31:27+00	confirmed	retrieved
4	70파0004	27	2026-04-21 19:57:26+00	2026-04-21 21:09:26+00	confirmed	retrieved
5	67사0005	1	2026-04-21 08:26:41+00	2026-04-21 11:42:41+00	confirmed	retrieved
6	63차0006	3	2026-04-21 09:01:47+00	2026-04-21 13:15:47+00	confirmed	retrieved
7	40마0007	28	2026-04-21 16:43:03+00	2026-04-22 00:38:03+00	confirmed	retrieved
8	19아0008	21	2026-04-21 14:18:16+00	2026-04-21 17:40:16+00	confirmed	retrieved
9	19차0009	18	2026-04-21 18:25:50+00	2026-04-21 22:59:50+00	confirmed	retrieved
10	37아0010	28	2026-04-21 05:27:14+00	2026-04-21 11:57:14+00	confirmed	retrieved
11	36차0011	9	2026-04-21 19:17:39+00	2026-04-22 01:54:39+00	confirmed	retrieved
12	20사0012	17	2026-04-21 09:38:45+00	2026-04-21 10:34:45+00	confirmed	retrieved
13	65타0013	5	2026-04-21 08:00:40+00	2026-04-21 12:23:40+00	confirmed	retrieved
14	72차0014	1	2026-04-21 22:01:02+00	2026-04-21 23:22:02+00	confirmed	retrieved
15	96하0015	1	2026-04-21 08:20:29+00	2026-04-21 10:40:29+00	confirmed	retrieved
16	42아0016	12	2026-04-21 12:24:54+00	2026-04-21 19:19:54+00	confirmed	retrieved
17	19호0017	7	2026-04-21 07:59:37+00	2026-04-21 09:06:37+00	confirmed	retrieved
18	21카0018	13	2026-04-21 12:38:07+00	2026-04-21 19:20:07+00	confirmed	retrieved
19	27마0019	8	2026-04-21 09:43:21+00	2026-04-21 17:12:21+00	confirmed	retrieved
20	90마0020	5	2026-04-21 19:50:42+00	2026-04-22 00:18:42+00	confirmed	retrieved
21	86다0021	8	2026-04-21 10:37:21+00	2026-04-21 15:52:21+00	confirmed	retrieved
22	42호0022	13	2026-04-21 13:09:51+00	2026-04-21 19:41:51+00	confirmed	retrieved
23	29파0023	27	2026-04-21 11:45:55+00	2026-04-21 15:09:55+00	confirmed	retrieved
24	49하0024	13	2026-04-21 20:00:05+00	2026-04-22 02:50:05+00	confirmed	retrieved
25	74허0025	21	2026-04-21 05:27:10+00	2026-04-21 06:17:10+00	confirmed	retrieved
26	51호0026	20	2026-04-21 19:43:33+00	2026-04-21 22:20:33+00	confirmed	retrieved
27	22허0027	18	2026-04-22 10:56:25+00	2026-04-22 14:18:25+00	confirmed	retrieved
28	99자0028	26	2026-04-22 09:47:55+00	2026-04-22 10:16:55+00	confirmed	retrieved
29	43바0029	28	2026-04-22 07:38:53+00	2026-04-22 09:51:53+00	confirmed	retrieved
30	55하0030	3	2026-04-22 05:13:11+00	2026-04-22 05:46:11+00	confirmed	retrieved
31	96바0031	15	2026-04-22 11:40:08+00	2026-04-22 13:08:08+00	confirmed	retrieved
32	47자0032	15	2026-04-22 19:21:40+00	2026-04-23 00:24:40+00	confirmed	retrieved
33	93자0033	3	2026-04-22 20:26:49+00	2026-04-23 00:27:49+00	confirmed	retrieved
34	95사0034	8	2026-04-22 12:35:30+00	2026-04-22 18:11:30+00	confirmed	retrieved
35	96다0035	22	2026-04-22 21:14:49+00	2026-04-23 01:33:49+00	confirmed	retrieved
36	43차0036	12	2026-04-22 00:50:24+00	2026-04-22 06:48:24+00	confirmed	retrieved
37	65허0037	16	2026-04-22 18:59:00+00	2026-04-23 00:32:00+00	confirmed	retrieved
38	40타0038	2	2026-04-22 18:17:36+00	2026-04-22 18:45:36+00	confirmed	retrieved
39	58자0039	22	2026-04-22 11:01:56+00	2026-04-22 12:54:56+00	confirmed	retrieved
40	12하0040	20	2026-04-22 19:23:15+00	2026-04-22 23:12:15+00	confirmed	retrieved
41	46자0041	4	2026-04-22 08:28:21+00	2026-04-22 12:56:21+00	confirmed	retrieved
42	66호0042	20	2026-04-22 13:06:34+00	2026-04-22 13:58:34+00	confirmed	retrieved
43	90사0043	8	2026-04-22 18:06:11+00	2026-04-22 20:10:11+00	confirmed	retrieved
44	12파0044	17	2026-04-22 19:56:10+00	2026-04-22 21:01:10+00	confirmed	retrieved
45	34나0045	2	2026-04-22 14:28:38+00	2026-04-22 18:10:38+00	confirmed	retrieved
46	97파0046	16	2026-04-22 16:40:37+00	2026-04-22 19:45:37+00	confirmed	retrieved
47	86바0047	11	2026-04-22 18:11:37+00	2026-04-23 00:06:37+00	confirmed	retrieved
48	57다0048	6	2026-04-23 08:11:45+00	2026-04-23 13:02:45+00	confirmed	retrieved
49	40사0049	13	2026-04-23 07:58:25+00	2026-04-23 15:44:25+00	confirmed	retrieved
50	68다0050	2	2026-04-23 16:07:24+00	2026-04-23 18:23:24+00	confirmed	retrieved
51	39다0051	17	2026-04-23 16:32:17+00	2026-04-23 21:52:17+00	confirmed	retrieved
52	36다0052	8	2026-04-23 15:25:38+00	2026-04-23 17:47:38+00	confirmed	retrieved
53	35아0053	11	2026-04-23 08:08:23+00	2026-04-23 08:59:23+00	confirmed	retrieved
54	55라0054	28	2026-04-23 12:25:08+00	2026-04-23 15:09:08+00	confirmed	retrieved
55	67호0055	21	2026-04-23 14:52:05+00	2026-04-23 16:32:05+00	confirmed	retrieved
56	94허0056	25	2026-04-23 09:27:40+00	2026-04-23 13:10:40+00	confirmed	retrieved
57	50사0057	22	2026-04-23 19:42:11+00	2026-04-24 00:50:11+00	confirmed	retrieved
58	23카0058	22	2026-04-23 09:38:47+00	2026-04-23 16:34:47+00	confirmed	retrieved
59	96다0059	1	2026-04-23 06:57:35+00	2026-04-23 08:15:35+00	confirmed	retrieved
60	77차0060	1	2026-04-23 03:39:02+00	2026-04-23 04:24:02+00	confirmed	retrieved
61	72사0061	8	2026-04-23 11:08:47+00	2026-04-23 18:58:47+00	confirmed	retrieved
62	22나0062	9	2026-04-23 13:40:26+00	2026-04-23 14:29:26+00	confirmed	retrieved
63	30사0063	23	2026-04-23 09:28:42+00	2026-04-23 16:01:42+00	confirmed	retrieved
64	33아0064	14	2026-04-23 10:02:00+00	2026-04-23 10:58:00+00	confirmed	retrieved
65	36나0065	9	2026-04-23 13:49:32+00	2026-04-23 18:48:32+00	confirmed	retrieved
66	85마0066	26	2026-04-23 18:42:22+00	2026-04-24 02:00:22+00	confirmed	retrieved
67	76아0067	27	2026-04-23 14:34:50+00	2026-04-23 16:48:50+00	confirmed	retrieved
68	25나0068	28	2026-04-23 15:11:45+00	2026-04-23 21:11:45+00	confirmed	retrieved
69	91라0069	21	2026-04-23 12:49:15+00	2026-04-23 13:15:15+00	confirmed	retrieved
70	50사0070	13	2026-04-24 04:16:00+00	2026-04-24 10:49:00+00	confirmed	retrieved
71	74가0071	11	2026-04-24 10:43:28+00	2026-04-24 12:04:28+00	confirmed	retrieved
72	74사0072	3	2026-04-24 19:48:04+00	2026-04-25 02:31:04+00	confirmed	retrieved
73	17타0073	7	2026-04-24 10:01:03+00	2026-04-24 10:41:03+00	confirmed	retrieved
74	95가0074	27	2026-04-24 19:44:16+00	2026-04-24 21:22:16+00	confirmed	retrieved
75	27바0075	24	2026-04-24 19:01:30+00	2026-04-24 19:41:30+00	confirmed	retrieved
76	25라0076	27	2026-04-24 19:24:01+00	2026-04-24 23:35:01+00	confirmed	retrieved
77	42바0077	10	2026-04-24 16:16:49+00	2026-04-24 21:19:49+00	confirmed	retrieved
78	31허0078	2	2026-04-24 08:19:07+00	2026-04-24 11:04:07+00	confirmed	retrieved
79	66하0079	3	2026-04-24 20:22:37+00	2026-04-25 00:22:37+00	confirmed	retrieved
80	58허0080	24	2026-04-24 17:45:49+00	2026-04-24 18:24:49+00	confirmed	retrieved
81	72라0081	21	2026-04-24 17:50:09+00	2026-04-24 19:27:09+00	confirmed	retrieved
82	21자0082	28	2026-04-24 12:55:47+00	2026-04-24 19:35:47+00	confirmed	retrieved
83	39카0083	17	2026-04-24 20:41:42+00	2026-04-24 21:52:42+00	confirmed	retrieved
84	36자0084	7	2026-04-24 09:54:00+00	2026-04-24 13:01:00+00	confirmed	retrieved
85	20마0085	12	2026-04-24 19:02:17+00	2026-04-25 00:36:17+00	confirmed	retrieved
86	45타0086	14	2026-04-24 11:32:38+00	2026-04-24 14:32:38+00	confirmed	retrieved
87	54카0087	18	2026-04-24 09:20:26+00	2026-04-24 11:06:26+00	confirmed	retrieved
88	64사0088	13	2026-04-24 09:02:37+00	2026-04-24 16:50:37+00	confirmed	retrieved
89	64호0089	14	2026-04-24 20:47:11+00	2026-04-24 22:44:11+00	confirmed	retrieved
90	17타0090	13	2026-04-24 08:17:26+00	2026-04-24 13:59:26+00	confirmed	retrieved
91	33라0091	6	2026-04-25 07:00:48+00	2026-04-25 10:24:48+00	confirmed	retrieved
92	47바0092	8	2026-04-25 18:57:32+00	2026-04-25 20:44:32+00	confirmed	retrieved
93	43다0093	7	2026-04-25 18:37:58+00	2026-04-25 21:15:58+00	confirmed	retrieved
94	30사0094	22	2026-04-25 19:11:38+00	2026-04-25 20:22:38+00	confirmed	retrieved
95	72카0095	1	2026-04-25 11:07:27+00	2026-04-25 17:07:27+00	confirmed	retrieved
96	89나0096	19	2026-04-25 00:03:58+00	2026-04-25 06:57:58+00	confirmed	retrieved
97	93허0097	26	2026-04-25 13:55:55+00	2026-04-25 14:50:55+00	confirmed	retrieved
98	41차0098	12	2026-04-25 12:20:19+00	2026-04-25 12:46:19+00	confirmed	retrieved
99	91차0099	12	2026-04-25 14:03:33+00	2026-04-25 15:23:33+00	confirmed	retrieved
100	10마0100	27	2026-04-25 21:03:35+00	2026-04-25 23:00:35+00	confirmed	retrieved
101	78바0101	4	2026-04-25 12:16:59+00	2026-04-25 17:41:59+00	confirmed	retrieved
102	29호0102	7	2026-04-25 22:51:01+00	2026-04-26 03:21:01+00	confirmed	retrieved
103	93라0103	14	2026-04-25 09:45:23+00	2026-04-25 17:40:23+00	confirmed	retrieved
104	91라0104	6	2026-04-25 07:28:45+00	2026-04-25 12:23:45+00	confirmed	retrieved
105	28허0105	26	2026-04-25 16:19:08+00	2026-04-25 18:44:08+00	confirmed	retrieved
106	58가0106	2	2026-04-25 21:55:29+00	2026-04-26 03:34:29+00	confirmed	retrieved
107	97가0107	13	2026-04-25 09:48:10+00	2026-04-25 10:49:10+00	confirmed	retrieved
108	14가0108	11	2026-04-25 19:48:40+00	2026-04-25 22:55:40+00	confirmed	retrieved
109	48라0109	5	2026-04-25 19:41:58+00	2026-04-25 23:09:58+00	confirmed	retrieved
110	66바0110	11	2026-04-25 09:50:49+00	2026-04-25 14:41:49+00	confirmed	retrieved
111	77가0111	21	2026-04-25 18:34:14+00	2026-04-26 02:34:14+00	confirmed	retrieved
112	14파0112	17	2026-04-25 18:48:47+00	2026-04-26 01:40:47+00	confirmed	retrieved
113	23하0113	5	2026-04-25 21:18:42+00	2026-04-26 03:18:42+00	confirmed	retrieved
114	94마0114	3	2026-04-25 09:28:22+00	2026-04-25 12:05:22+00	confirmed	retrieved
115	97나0115	4	2026-04-25 04:38:22+00	2026-04-25 10:17:22+00	confirmed	retrieved
116	90사0116	17	2026-04-25 04:38:07+00	2026-04-25 09:10:07+00	confirmed	retrieved
117	93하0117	1	2026-04-25 11:26:54+00	2026-04-25 15:27:54+00	confirmed	retrieved
118	12파0118	23	2026-04-25 08:54:15+00	2026-04-25 12:12:15+00	confirmed	retrieved
119	48타0119	14	2026-04-25 07:07:49+00	2026-04-25 14:10:49+00	confirmed	retrieved
120	62파0120	27	2026-04-25 04:15:12+00	2026-04-25 08:26:12+00	confirmed	retrieved
121	19사0121	4	2026-04-25 08:53:36+00	2026-04-25 16:08:36+00	confirmed	retrieved
122	38호0122	15	2026-04-25 19:58:59+00	2026-04-25 22:04:59+00	confirmed	retrieved
123	89마0123	28	2026-04-25 20:50:34+00	2026-04-26 02:30:34+00	confirmed	retrieved
124	19타0124	18	2026-04-25 22:28:24+00	2026-04-25 23:07:24+00	confirmed	retrieved
125	43나0125	19	2026-04-25 08:08:29+00	2026-04-25 10:26:29+00	confirmed	retrieved
126	24자0126	12	2026-04-26 15:38:24+00	2026-04-26 17:06:24+00	confirmed	retrieved
127	70가0127	11	2026-04-26 08:28:45+00	2026-04-26 12:50:45+00	confirmed	retrieved
128	55바0128	15	2026-04-26 12:37:47+00	2026-04-26 13:21:47+00	confirmed	retrieved
129	43사0129	7	2026-04-26 22:37:46+00	2026-04-27 05:27:46+00	confirmed	retrieved
130	14타0130	18	2026-04-26 19:01:14+00	2026-04-26 21:44:14+00	confirmed	retrieved
131	91카0131	28	2026-04-26 11:34:12+00	2026-04-26 16:23:12+00	confirmed	retrieved
132	39타0132	13	2026-04-26 08:47:53+00	2026-04-26 12:19:53+00	confirmed	retrieved
133	29다0133	11	2026-04-26 11:36:10+00	2026-04-26 17:28:10+00	confirmed	retrieved
134	95카0134	5	2026-04-26 03:26:41+00	2026-04-26 07:01:41+00	confirmed	retrieved
135	58하0135	16	2026-04-26 09:42:02+00	2026-04-26 15:44:02+00	confirmed	retrieved
136	81차0136	9	2026-04-26 20:04:27+00	2026-04-26 22:33:27+00	confirmed	retrieved
137	71다0137	18	2026-04-26 17:29:33+00	2026-04-26 23:27:33+00	confirmed	retrieved
138	92마0138	15	2026-04-26 12:21:59+00	2026-04-26 16:07:59+00	confirmed	retrieved
139	65허0139	1	2026-04-26 17:14:54+00	2026-04-26 23:00:54+00	confirmed	retrieved
140	48카0140	19	2026-04-26 12:22:36+00	2026-04-26 19:38:36+00	confirmed	retrieved
141	92가0141	7	2026-04-26 17:40:00+00	2026-04-27 00:35:00+00	confirmed	retrieved
142	55타0142	24	2026-04-26 18:57:36+00	2026-04-26 22:38:36+00	confirmed	retrieved
143	70자0143	8	2026-04-26 17:05:50+00	2026-04-27 00:39:50+00	confirmed	retrieved
144	11호0144	1	2026-04-27 22:06:33+00	2026-04-28 04:56:33+00	confirmed	retrieved
145	52카0145	22	2026-04-27 20:50:23+00	2026-04-28 04:10:23+00	confirmed	retrieved
146	54아0146	12	2026-04-27 10:40:02+00	2026-04-27 16:36:02+00	confirmed	retrieved
147	56사0147	1	2026-04-27 16:13:59+00	2026-04-27 19:38:59+00	confirmed	retrieved
148	42라0148	7	2026-04-27 11:24:10+00	2026-04-27 14:47:10+00	confirmed	retrieved
149	91사0149	14	2026-04-27 15:39:58+00	2026-04-27 21:58:58+00	confirmed	retrieved
150	33나0150	7	2026-04-27 02:54:53+00	2026-04-27 03:55:53+00	confirmed	retrieved
151	40마0151	13	2026-04-27 09:59:00+00	2026-04-27 15:28:00+00	confirmed	retrieved
152	40파0152	5	2026-04-27 20:39:36+00	2026-04-28 00:06:36+00	confirmed	retrieved
153	60마0153	18	2026-04-27 18:43:54+00	2026-04-27 20:59:54+00	confirmed	retrieved
154	27차0154	18	2026-04-27 16:58:34+00	2026-04-27 22:00:34+00	confirmed	retrieved
155	89사0155	23	2026-04-27 17:25:55+00	2026-04-28 00:57:55+00	confirmed	retrieved
156	77사0156	22	2026-04-27 20:58:03+00	2026-04-27 22:33:03+00	confirmed	retrieved
157	50다0157	6	2026-04-27 14:47:23+00	2026-04-27 19:21:23+00	confirmed	retrieved
158	36카0158	1	2026-04-27 21:56:34+00	2026-04-28 05:07:34+00	confirmed	retrieved
159	45사0159	19	2026-04-27 20:40:44+00	2026-04-27 23:53:44+00	confirmed	retrieved
160	13가0160	24	2026-04-27 20:01:50+00	2026-04-28 00:28:50+00	confirmed	retrieved
161	78카0161	5	2026-04-28 21:40:29+00	2026-04-29 04:00:29+00	confirmed	retrieved
162	45다0162	21	2026-04-28 17:54:47+00	2026-04-28 21:31:47+00	confirmed	retrieved
163	96나0163	26	2026-04-28 07:24:26+00	2026-04-28 13:58:26+00	confirmed	retrieved
164	58사0164	2	2026-04-28 09:57:51+00	2026-04-28 11:55:51+00	confirmed	retrieved
165	94다0165	7	2026-04-28 12:04:22+00	2026-04-28 17:06:22+00	confirmed	retrieved
166	62카0166	27	2026-04-28 15:02:24+00	2026-04-28 21:56:24+00	confirmed	retrieved
167	77다0167	26	2026-04-28 19:34:31+00	2026-04-28 20:57:31+00	confirmed	retrieved
168	68아0168	24	2026-04-28 09:07:29+00	2026-04-28 14:06:29+00	confirmed	retrieved
169	95사0169	2	2026-04-28 22:24:51+00	2026-04-29 03:21:51+00	confirmed	retrieved
170	46자0170	21	2026-04-28 08:55:23+00	2026-04-28 10:44:23+00	confirmed	retrieved
171	66타0171	7	2026-04-28 08:48:55+00	2026-04-28 12:28:55+00	confirmed	retrieved
172	73가0172	4	2026-04-28 02:11:31+00	2026-04-28 04:51:31+00	confirmed	retrieved
173	58차0173	23	2026-04-28 19:11:24+00	2026-04-28 20:01:24+00	confirmed	retrieved
174	68나0174	16	2026-04-28 17:48:05+00	2026-04-29 01:19:05+00	confirmed	retrieved
175	10나0175	23	2026-04-28 22:10:01+00	2026-04-29 01:15:01+00	confirmed	retrieved
176	10타0176	13	2026-04-28 13:14:47+00	2026-04-28 14:36:47+00	confirmed	retrieved
177	40파0177	2	2026-04-28 19:05:44+00	2026-04-28 21:55:44+00	confirmed	retrieved
178	64파0178	24	2026-04-28 08:08:57+00	2026-04-28 09:45:57+00	confirmed	retrieved
179	49라0179	1	2026-04-28 10:18:01+00	2026-04-28 14:40:01+00	confirmed	retrieved
180	23호0180	20	2026-04-28 15:39:47+00	2026-04-28 21:12:47+00	confirmed	retrieved
181	41다0181	26	2026-04-28 14:28:47+00	2026-04-28 16:35:47+00	confirmed	retrieved
182	90아0182	9	2026-04-28 14:52:42+00	2026-04-28 17:46:42+00	confirmed	retrieved
183	67사0183	11	2026-04-28 18:32:04+00	2026-04-28 19:31:04+00	confirmed	retrieved
184	71하0184	2	2026-04-28 10:22:38+00	2026-04-28 12:04:38+00	confirmed	retrieved
185	33마0185	25	2026-04-28 18:45:21+00	2026-04-28 21:26:21+00	confirmed	retrieved
186	51아0186	5	2026-04-29 12:52:26+00	2026-04-29 13:39:26+00	confirmed	retrieved
187	73파0187	6	2026-04-29 17:44:37+00	2026-04-29 18:04:37+00	confirmed	retrieved
188	36사0188	8	2026-04-29 13:35:13+00	2026-04-29 19:31:13+00	confirmed	retrieved
189	69하0189	15	2026-04-29 17:47:24+00	2026-04-30 01:38:24+00	confirmed	retrieved
190	35아0190	27	2026-04-29 20:34:06+00	2026-04-29 22:05:06+00	confirmed	retrieved
191	31라0191	27	2026-04-29 09:57:37+00	2026-04-29 12:42:37+00	confirmed	retrieved
192	81카0192	16	2026-04-29 21:02:09+00	2026-04-30 02:52:09+00	confirmed	retrieved
193	89타0193	8	2026-04-29 05:19:20+00	2026-04-29 06:38:20+00	confirmed	retrieved
194	71허0194	22	2026-04-29 08:38:50+00	2026-04-29 11:45:50+00	confirmed	retrieved
195	71자0195	2	2026-04-29 00:31:08+00	2026-04-29 02:54:08+00	confirmed	retrieved
196	44바0196	17	2026-04-29 18:22:56+00	2026-04-30 00:06:56+00	confirmed	retrieved
197	34호0197	11	2026-04-29 09:44:33+00	2026-04-29 11:08:33+00	confirmed	retrieved
198	17아0198	14	2026-04-29 15:28:41+00	2026-04-29 22:19:41+00	confirmed	retrieved
199	32라0199	28	2026-04-29 21:06:37+00	2026-04-30 01:51:37+00	confirmed	retrieved
200	89다0200	17	2026-04-29 18:21:08+00	2026-04-30 01:05:08+00	confirmed	retrieved
201	42파0201	19	2026-04-29 13:56:10+00	2026-04-29 21:10:10+00	confirmed	retrieved
202	82라0202	3	2026-04-30 07:37:57+00	2026-04-30 12:57:57+00	confirmed	retrieved
203	53카0203	2	2026-04-30 21:16:34+00	2026-05-01 00:40:34+00	confirmed	retrieved
204	62자0204	2	2026-04-30 11:31:08+00	2026-04-30 14:20:08+00	confirmed	retrieved
205	60마0205	19	2026-04-30 20:11:04+00	2026-04-30 23:32:04+00	confirmed	retrieved
206	98마0206	15	2026-04-30 12:14:23+00	2026-04-30 14:25:23+00	confirmed	retrieved
207	78타0207	27	2026-04-30 11:58:31+00	2026-04-30 18:59:31+00	confirmed	retrieved
208	78카0208	23	2026-04-30 20:24:55+00	2026-05-01 00:58:55+00	confirmed	retrieved
209	99라0209	11	2026-04-30 07:08:12+00	2026-04-30 07:55:12+00	confirmed	retrieved
210	70파0210	18	2026-04-30 16:40:10+00	2026-05-01 00:33:10+00	confirmed	retrieved
211	62하0211	6	2026-04-30 21:55:24+00	2026-04-30 22:42:24+00	confirmed	retrieved
212	26나0212	5	2026-04-30 09:21:14+00	2026-04-30 14:38:14+00	confirmed	retrieved
213	94사0213	22	2026-04-30 09:12:04+00	2026-04-30 14:21:04+00	confirmed	retrieved
214	78다0214	19	2026-04-30 14:51:49+00	2026-04-30 15:52:49+00	confirmed	retrieved
215	54마0215	16	2026-04-30 19:31:09+00	2026-05-01 00:56:09+00	confirmed	retrieved
216	56카0216	20	2026-04-30 09:30:41+00	2026-04-30 12:44:41+00	confirmed	retrieved
217	93파0217	16	2026-04-30 10:00:19+00	2026-04-30 11:43:19+00	confirmed	retrieved
218	95사0218	5	2026-05-01 09:39:23+00	2026-05-01 13:16:23+00	confirmed	retrieved
219	15카0219	7	2026-05-01 08:30:36+00	2026-05-01 09:20:36+00	confirmed	retrieved
220	33차0220	25	2026-05-01 05:11:34+00	2026-05-01 10:57:34+00	confirmed	retrieved
221	83파0221	4	2026-05-01 17:14:14+00	2026-05-01 21:16:14+00	confirmed	retrieved
222	87타0222	25	2026-05-01 17:59:31+00	2026-05-01 19:00:31+00	confirmed	retrieved
223	24라0223	1	2026-05-01 11:55:08+00	2026-05-01 16:51:08+00	confirmed	retrieved
224	32가0224	25	2026-05-01 18:14:22+00	2026-05-01 19:22:22+00	confirmed	retrieved
225	23자0225	8	2026-05-01 04:02:28+00	2026-05-01 11:54:28+00	confirmed	retrieved
226	34가0226	4	2026-05-01 21:52:28+00	2026-05-02 05:23:28+00	confirmed	retrieved
227	92바0227	11	2026-05-01 12:40:09+00	2026-05-01 17:06:09+00	confirmed	retrieved
228	66아0228	11	2026-05-01 20:51:02+00	2026-05-01 22:59:02+00	confirmed	retrieved
229	42자0229	17	2026-05-01 15:04:15+00	2026-05-01 22:09:15+00	confirmed	retrieved
230	10나0230	2	2026-05-01 16:37:23+00	2026-05-01 17:49:23+00	confirmed	retrieved
231	22자0231	15	2026-05-01 07:07:44+00	2026-05-01 14:50:44+00	confirmed	retrieved
232	50가0232	18	2026-05-01 09:34:14+00	2026-05-01 15:40:14+00	confirmed	retrieved
233	12타0233	11	2026-05-01 11:03:17+00	2026-05-01 14:10:17+00	confirmed	retrieved
234	50바0234	28	2026-05-01 20:42:58+00	2026-05-02 01:56:58+00	confirmed	retrieved
235	31호0235	18	2026-05-01 21:56:06+00	2026-05-02 05:06:06+00	confirmed	retrieved
236	92가0236	20	2026-05-02 07:30:57+00	2026-05-02 10:11:57+00	confirmed	retrieved
237	10하0237	1	2026-05-02 09:10:11+00	2026-05-02 14:01:11+00	confirmed	retrieved
238	11마0238	26	2026-05-02 23:07:27+00	2026-05-02 23:27:27+00	confirmed	retrieved
239	64가0239	20	2026-05-02 10:25:27+00	2026-05-02 17:19:27+00	confirmed	retrieved
240	53차0240	25	2026-05-02 10:06:06+00	2026-05-02 16:31:06+00	confirmed	retrieved
241	97하0241	20	2026-05-02 12:07:57+00	2026-05-02 13:36:57+00	confirmed	retrieved
242	32자0242	4	2026-05-02 11:17:43+00	2026-05-02 13:14:43+00	confirmed	retrieved
243	93바0243	17	2026-05-02 16:56:58+00	2026-05-02 21:48:58+00	confirmed	retrieved
244	96나0244	5	2026-05-02 20:19:04+00	2026-05-02 22:28:04+00	confirmed	retrieved
245	30카0245	11	2026-05-02 17:18:39+00	2026-05-02 18:32:39+00	confirmed	retrieved
246	50나0246	8	2026-05-02 11:45:23+00	2026-05-02 13:05:23+00	confirmed	retrieved
247	71다0247	9	2026-05-02 21:56:13+00	2026-05-03 04:10:13+00	confirmed	retrieved
248	59마0248	13	2026-05-02 18:00:01+00	2026-05-02 21:55:01+00	confirmed	retrieved
249	39나0249	20	2026-05-02 09:38:09+00	2026-05-02 13:14:09+00	confirmed	retrieved
250	13타0250	28	2026-05-02 07:19:52+00	2026-05-02 12:38:52+00	confirmed	retrieved
251	84나0251	21	2026-05-02 22:45:37+00	2026-05-03 06:12:37+00	confirmed	retrieved
252	33차0252	9	2026-05-02 08:16:53+00	2026-05-02 13:43:53+00	confirmed	retrieved
253	76호0253	4	2026-05-02 14:47:06+00	2026-05-02 22:02:06+00	confirmed	retrieved
254	35사0254	6	2026-05-02 18:31:52+00	2026-05-02 21:43:52+00	confirmed	retrieved
255	19마0255	13	2026-05-02 20:12:21+00	2026-05-03 01:32:21+00	confirmed	retrieved
256	27하0256	2	2026-05-02 19:14:41+00	2026-05-03 00:32:41+00	confirmed	retrieved
257	70마0257	4	2026-05-02 09:48:45+00	2026-05-02 15:37:45+00	confirmed	retrieved
258	71자0258	6	2026-05-02 22:28:36+00	2026-05-03 04:01:36+00	confirmed	retrieved
259	83마0259	16	2026-05-02 16:07:22+00	2026-05-03 00:03:22+00	confirmed	retrieved
260	31가0260	8	2026-05-02 20:30:47+00	2026-05-03 03:17:47+00	confirmed	retrieved
261	76자0261	14	2026-05-02 07:41:35+00	2026-05-02 08:54:35+00	confirmed	retrieved
262	71나0262	14	2026-05-02 15:42:29+00	2026-05-02 19:39:29+00	confirmed	retrieved
263	71차0263	1	2026-05-02 22:36:15+00	2026-05-03 00:23:15+00	confirmed	retrieved
264	82가0264	10	2026-05-02 19:12:09+00	2026-05-03 00:23:09+00	confirmed	retrieved
265	99카0265	10	2026-05-03 19:02:54+00	2026-05-03 23:16:54+00	confirmed	retrieved
266	33나0266	22	2026-05-03 11:49:57+00	2026-05-03 15:58:57+00	confirmed	retrieved
267	22라0267	8	2026-05-03 16:38:18+00	2026-05-03 22:39:18+00	confirmed	retrieved
268	56차0268	28	2026-05-03 10:19:36+00	2026-05-03 12:52:36+00	confirmed	retrieved
269	40바0269	11	2026-05-03 21:01:09+00	2026-05-03 23:43:09+00	confirmed	retrieved
270	96허0270	19	2026-05-03 16:57:37+00	2026-05-03 23:21:37+00	confirmed	retrieved
271	72허0271	19	2026-05-03 09:48:37+00	2026-05-03 14:55:37+00	confirmed	retrieved
272	33자0272	20	2026-05-03 17:42:23+00	2026-05-04 01:07:23+00	confirmed	retrieved
273	15카0273	6	2026-05-03 17:44:33+00	2026-05-03 23:12:33+00	confirmed	retrieved
274	92바0274	12	2026-05-03 12:44:50+00	2026-05-03 16:09:50+00	confirmed	retrieved
275	82호0275	16	2026-05-03 16:04:55+00	2026-05-03 22:12:55+00	confirmed	retrieved
276	78나0276	7	2026-05-03 07:37:18+00	2026-05-03 14:43:18+00	confirmed	retrieved
277	29다0277	7	2026-05-03 15:40:59+00	2026-05-03 16:29:59+00	confirmed	retrieved
278	42가0278	11	2026-05-03 08:19:15+00	2026-05-03 16:16:15+00	confirmed	retrieved
279	43나0279	2	2026-05-03 20:05:13+00	2026-05-03 21:19:13+00	confirmed	retrieved
280	19나0280	27	2026-05-03 07:51:19+00	2026-05-03 10:39:19+00	confirmed	retrieved
281	70차0281	28	2026-05-03 18:40:08+00	2026-05-04 00:24:08+00	confirmed	retrieved
282	71바0282	12	2026-05-03 11:45:06+00	2026-05-03 17:05:06+00	confirmed	retrieved
283	57자0283	28	2026-05-03 10:41:42+00	2026-05-03 13:32:42+00	confirmed	retrieved
284	48아0284	18	2026-05-03 20:27:27+00	2026-05-04 02:55:27+00	confirmed	retrieved
285	10호0285	2	2026-05-03 20:23:25+00	2026-05-03 21:13:25+00	confirmed	retrieved
286	20호0286	12	2026-05-03 09:11:53+00	2026-05-03 15:13:53+00	confirmed	retrieved
287	31자0287	28	2026-05-03 20:36:59+00	2026-05-04 02:12:59+00	confirmed	retrieved
288	47나0288	22	2026-05-03 10:53:28+00	2026-05-03 15:13:28+00	confirmed	retrieved
289	53차0289	11	2026-05-03 03:01:01+00	2026-05-03 09:50:01+00	confirmed	retrieved
290	52자0290	19	2026-05-03 20:15:47+00	2026-05-03 21:51:47+00	confirmed	retrieved
291	65나0291	12	2026-05-03 08:29:57+00	2026-05-03 09:20:57+00	confirmed	retrieved
292	56카0292	13	2026-05-03 15:25:37+00	2026-05-03 19:07:37+00	confirmed	retrieved
293	46마0293	21	2026-05-03 07:24:10+00	2026-05-03 13:55:10+00	confirmed	retrieved
294	82아0294	15	2026-05-03 08:10:24+00	2026-05-03 11:25:24+00	confirmed	retrieved
295	22허0295	26	2026-05-03 10:56:00+00	2026-05-03 14:00:00+00	confirmed	retrieved
296	40호0296	22	2026-05-03 08:26:29+00	2026-05-03 13:47:29+00	confirmed	retrieved
297	53카0297	21	2026-05-03 07:06:14+00	2026-05-03 07:46:14+00	confirmed	retrieved
298	45자0298	16	2026-05-04 14:26:23+00	2026-05-04 16:05:23+00	confirmed	retrieved
299	90파0299	13	2026-05-04 19:15:29+00	2026-05-04 21:21:29+00	confirmed	retrieved
300	75아0300	7	2026-05-04 18:09:02+00	2026-05-04 22:10:02+00	confirmed	retrieved
301	98차0301	22	2026-05-04 22:06:29+00	2026-05-04 23:04:29+00	confirmed	retrieved
302	22타0302	24	2026-05-04 20:51:44+00	2026-05-05 02:35:44+00	confirmed	retrieved
303	64아0303	9	2026-05-04 12:18:48+00	2026-05-04 17:00:48+00	confirmed	retrieved
304	68차0304	5	2026-05-04 11:05:03+00	2026-05-04 12:32:03+00	confirmed	retrieved
305	92아0305	11	2026-05-04 10:03:30+00	2026-05-04 17:57:30+00	confirmed	retrieved
306	28아0306	7	2026-05-04 14:53:48+00	2026-05-04 17:58:48+00	confirmed	retrieved
307	20카0307	22	2026-05-04 18:56:11+00	2026-05-04 23:57:11+00	confirmed	retrieved
308	35라0308	3	2026-05-04 19:29:56+00	2026-05-04 21:42:56+00	confirmed	retrieved
309	12하0309	14	2026-05-04 16:06:41+00	2026-05-04 21:32:41+00	confirmed	retrieved
310	43하0310	16	2026-05-04 06:16:14+00	2026-05-04 10:28:14+00	confirmed	retrieved
311	45마0311	26	2026-05-04 09:50:22+00	2026-05-04 13:46:22+00	confirmed	retrieved
312	54카0312	11	2026-05-04 12:09:43+00	2026-05-04 14:49:43+00	confirmed	retrieved
313	73카0313	13	2026-05-04 18:06:32+00	2026-05-05 01:58:32+00	confirmed	retrieved
314	57타0314	19	2026-05-04 17:20:08+00	2026-05-05 00:47:08+00	confirmed	retrieved
315	90호0315	14	2026-05-04 05:35:22+00	2026-05-04 13:21:22+00	confirmed	retrieved
316	85바0316	3	2026-05-04 10:11:03+00	2026-05-04 16:56:03+00	confirmed	retrieved
317	59가0317	6	2026-05-04 09:20:12+00	2026-05-04 15:03:12+00	confirmed	retrieved
318	42아0318	3	2026-05-04 14:38:56+00	2026-05-04 19:36:56+00	confirmed	retrieved
319	92사0319	9	2026-05-04 10:16:16+00	2026-05-04 12:50:16+00	confirmed	retrieved
320	58바0320	15	2026-05-04 14:36:33+00	2026-05-04 22:15:33+00	confirmed	retrieved
321	56나0321	3	2026-05-04 19:17:14+00	2026-05-05 00:50:14+00	confirmed	retrieved
322	83라0322	28	2026-05-04 05:51:45+00	2026-05-04 06:54:45+00	confirmed	retrieved
323	52자0323	28	2026-05-04 03:29:56+00	2026-05-04 10:57:56+00	confirmed	retrieved
324	60자0324	15	2026-05-04 12:31:19+00	2026-05-04 18:24:19+00	confirmed	retrieved
325	75아0325	23	2026-05-04 20:54:18+00	2026-05-05 03:51:18+00	confirmed	retrieved
326	95하0326	7	2026-05-04 19:02:33+00	2026-05-04 19:27:33+00	confirmed	retrieved
327	75라0327	27	2026-05-04 19:35:26+00	2026-05-05 03:26:26+00	confirmed	retrieved
328	43하0328	8	2026-05-04 13:34:42+00	2026-05-04 17:54:42+00	confirmed	retrieved
329	64카0329	2	2026-05-05 18:32:43+00	2026-05-05 21:26:43+00	confirmed	retrieved
330	45호0330	11	2026-05-05 07:55:18+00	2026-05-05 11:34:18+00	confirmed	retrieved
331	79허0331	23	2026-05-05 08:46:58+00	2026-05-05 10:45:58+00	confirmed	retrieved
332	48마0332	6	2026-05-05 20:22:11+00	2026-05-05 20:56:11+00	confirmed	retrieved
333	10다0333	21	2026-05-05 17:56:29+00	2026-05-05 22:16:29+00	confirmed	retrieved
334	28나0334	24	2026-05-05 18:17:26+00	2026-05-06 00:09:26+00	confirmed	retrieved
335	16나0335	7	2026-05-05 19:41:00+00	2026-05-05 21:34:00+00	confirmed	retrieved
336	85나0336	4	2026-05-05 09:04:22+00	2026-05-05 16:16:22+00	confirmed	retrieved
337	84허0337	26	2026-05-05 07:51:03+00	2026-05-05 10:47:03+00	confirmed	retrieved
338	68카0338	26	2026-05-05 21:53:38+00	2026-05-06 00:56:38+00	confirmed	retrieved
339	90카0339	4	2026-05-05 06:11:54+00	2026-05-05 11:13:54+00	confirmed	retrieved
340	35호0340	27	2026-05-05 17:52:10+00	2026-05-05 22:50:10+00	confirmed	retrieved
341	97아0341	3	2026-05-05 17:49:16+00	2026-05-06 00:21:16+00	confirmed	retrieved
342	43나0342	28	2026-05-05 14:22:53+00	2026-05-05 18:22:53+00	confirmed	retrieved
343	85카0343	9	2026-05-05 20:52:28+00	2026-05-05 23:21:28+00	confirmed	retrieved
344	37호0344	21	2026-05-05 20:11:19+00	2026-05-06 01:22:19+00	confirmed	retrieved
345	21마0345	21	2026-05-05 09:06:18+00	2026-05-05 09:53:18+00	confirmed	retrieved
346	94차0346	15	2026-05-05 18:35:23+00	2026-05-05 20:23:23+00	confirmed	retrieved
347	72바0347	23	2026-05-05 17:29:04+00	2026-05-06 01:02:04+00	confirmed	retrieved
348	31타0348	5	2026-05-05 14:57:12+00	2026-05-05 22:10:12+00	confirmed	retrieved
349	39가0349	9	2026-05-05 13:11:07+00	2026-05-05 17:33:07+00	confirmed	retrieved
350	20아0350	26	2026-05-06 08:38:54+00	2026-05-06 12:10:54+00	confirmed	retrieved
351	25하0351	26	2026-05-06 17:18:57+00	2026-05-06 21:18:57+00	confirmed	retrieved
352	14사0352	23	2026-05-06 05:29:31+00	2026-05-06 09:52:31+00	confirmed	retrieved
353	25카0353	7	2026-05-06 10:19:25+00	2026-05-06 15:33:25+00	confirmed	retrieved
354	25나0354	23	2026-05-06 09:45:25+00	2026-05-06 15:56:25+00	confirmed	retrieved
355	10파0355	1	2026-05-06 20:30:03+00	2026-05-06 22:05:03+00	confirmed	retrieved
356	36자0356	14	2026-05-06 08:36:57+00	2026-05-06 13:40:57+00	confirmed	retrieved
357	35나0357	5	2026-05-06 18:21:34+00	2026-05-06 21:13:34+00	confirmed	retrieved
358	67자0358	18	2026-05-06 10:36:47+00	2026-05-06 18:03:47+00	confirmed	retrieved
359	92카0359	28	2026-05-06 08:09:34+00	2026-05-06 14:34:34+00	confirmed	retrieved
360	67바0360	11	2026-05-06 19:56:49+00	2026-05-07 03:33:49+00	confirmed	retrieved
361	64허0361	4	2026-05-06 18:35:23+00	2026-05-06 23:17:23+00	confirmed	retrieved
362	52사0362	3	2026-05-06 18:34:03+00	2026-05-07 00:16:03+00	confirmed	retrieved
363	14타0363	5	2026-05-06 11:39:06+00	2026-05-06 12:34:06+00	confirmed	retrieved
364	30라0364	9	2026-05-06 19:41:02+00	2026-05-06 22:19:02+00	confirmed	retrieved
365	76라0365	24	2026-05-06 21:52:49+00	2026-05-07 05:52:49+00	confirmed	retrieved
366	72나0366	3	2026-05-06 17:15:22+00	2026-05-07 00:08:22+00	confirmed	retrieved
367	70아0367	26	2026-05-07 03:25:52+00	2026-05-07 04:35:52+00	confirmed	retrieved
368	97카0368	24	2026-05-07 16:31:33+00	2026-05-07 21:29:33+00	confirmed	retrieved
369	73허0369	17	2026-05-07 18:40:16+00	2026-05-08 00:35:16+00	confirmed	retrieved
370	56카0370	14	2026-05-07 15:53:44+00	2026-05-07 16:31:44+00	confirmed	retrieved
371	97허0371	25	2026-05-07 12:34:48+00	2026-05-07 18:45:48+00	confirmed	retrieved
372	80가0372	10	2026-05-07 19:58:49+00	2026-05-08 00:45:49+00	confirmed	retrieved
373	22타0373	20	2026-05-07 08:45:04+00	2026-05-07 12:00:04+00	confirmed	retrieved
374	31사0374	4	2026-05-07 04:04:05+00	2026-05-07 12:04:05+00	confirmed	retrieved
375	41아0375	13	2026-05-07 22:23:58+00	2026-05-08 05:20:58+00	confirmed	retrieved
376	59하0376	8	2026-05-07 18:36:16+00	2026-05-07 23:30:16+00	confirmed	retrieved
377	21나0377	18	2026-05-07 02:53:25+00	2026-05-07 05:10:25+00	confirmed	retrieved
378	29호0378	27	2026-05-07 10:30:40+00	2026-05-07 12:33:40+00	confirmed	retrieved
379	57호0379	2	2026-05-07 02:47:00+00	2026-05-07 07:56:00+00	confirmed	retrieved
380	49마0380	14	2026-05-07 20:46:10+00	2026-05-08 03:36:10+00	confirmed	retrieved
381	11타0381	26	2026-05-07 19:42:39+00	2026-05-07 22:13:39+00	confirmed	retrieved
382	43카0382	8	2026-05-07 19:44:06+00	2026-05-08 00:53:06+00	confirmed	retrieved
383	36차0383	7	2026-05-07 11:05:17+00	2026-05-07 12:55:17+00	confirmed	retrieved
384	99나0384	14	2026-05-07 09:29:18+00	2026-05-07 15:09:18+00	confirmed	retrieved
385	46다0385	21	2026-05-07 19:55:45+00	2026-05-08 02:03:45+00	confirmed	retrieved
386	31가0386	6	2026-05-07 09:50:40+00	2026-05-07 15:20:40+00	confirmed	retrieved
387	75가0387	8	2026-05-07 20:12:31+00	2026-05-08 04:07:31+00	confirmed	retrieved
388	83허0388	21	2026-05-07 18:15:21+00	2026-05-07 20:45:21+00	confirmed	retrieved
389	66나0389	26	2026-05-07 20:58:27+00	2026-05-07 22:46:27+00	confirmed	retrieved
390	76자0390	8	2026-05-07 11:42:58+00	2026-05-07 15:14:58+00	confirmed	retrieved
391	72차0391	26	2026-05-07 22:06:41+00	2026-05-08 04:26:41+00	confirmed	retrieved
392	22바0392	28	2026-05-07 08:43:33+00	2026-05-07 13:39:33+00	confirmed	retrieved
393	61파0393	20	2026-05-07 12:02:12+00	2026-05-07 19:22:12+00	confirmed	retrieved
394	39자0394	16	2026-05-07 20:09:48+00	2026-05-07 20:29:48+00	confirmed	retrieved
395	49자0395	19	2026-05-07 20:49:21+00	2026-05-08 03:23:21+00	confirmed	retrieved
396	15마0396	13	2026-05-08 11:23:12+00	2026-05-08 18:32:12+00	confirmed	retrieved
397	25타0397	6	2026-05-08 07:15:44+00	2026-05-08 09:23:44+00	confirmed	retrieved
398	62타0398	24	2026-05-08 09:33:18+00	2026-05-08 13:49:18+00	confirmed	retrieved
399	58마0399	1	2026-05-08 07:46:53+00	2026-05-08 10:29:53+00	confirmed	retrieved
400	23차0400	1	2026-05-08 10:47:56+00	2026-05-08 17:37:56+00	confirmed	retrieved
401	28다0401	10	2026-05-08 21:33:49+00	2026-05-08 23:22:49+00	confirmed	retrieved
402	18타0402	21	2026-05-08 22:19:08+00	2026-05-09 03:09:08+00	confirmed	retrieved
403	62파0403	25	2026-05-08 19:52:00+00	2026-05-08 22:22:00+00	confirmed	retrieved
404	16허0404	25	2026-05-08 12:22:22+00	2026-05-08 18:40:22+00	confirmed	retrieved
405	24타0405	3	2026-05-08 20:02:36+00	2026-05-08 21:27:36+00	confirmed	retrieved
406	71나0406	9	2026-05-08 20:11:37+00	2026-05-08 22:22:37+00	confirmed	retrieved
407	58바0407	19	2026-05-08 07:51:00+00	2026-05-08 13:35:00+00	confirmed	retrieved
408	12다0408	5	2026-05-08 20:13:26+00	2026-05-08 23:49:26+00	confirmed	retrieved
409	55자0409	27	2026-05-08 10:42:01+00	2026-05-08 12:55:01+00	confirmed	retrieved
410	79바0410	4	2026-05-08 13:19:56+00	2026-05-08 19:33:56+00	confirmed	retrieved
411	35카0411	25	2026-05-08 20:41:53+00	2026-05-09 03:46:53+00	confirmed	retrieved
412	27나0412	10	2026-05-08 17:10:56+00	2026-05-08 22:44:56+00	confirmed	retrieved
413	23라0413	26	2026-05-08 09:32:40+00	2026-05-08 13:06:40+00	confirmed	retrieved
414	43차0414	27	2026-05-08 18:50:46+00	2026-05-09 01:22:46+00	confirmed	retrieved
415	56허0415	24	2026-05-08 20:23:36+00	2026-05-08 23:31:36+00	confirmed	retrieved
416	31바0416	11	2026-05-08 01:55:44+00	2026-05-08 03:22:44+00	confirmed	retrieved
417	63차0417	10	2026-05-08 11:01:07+00	2026-05-08 17:07:07+00	confirmed	retrieved
418	62파0418	9	2026-05-08 16:09:26+00	2026-05-08 20:33:26+00	confirmed	retrieved
419	82바0419	17	2026-05-08 22:00:15+00	2026-05-08 22:37:15+00	confirmed	retrieved
420	90마0420	22	2026-05-08 10:39:21+00	2026-05-08 11:35:21+00	confirmed	retrieved
421	79카0421	15	2026-05-09 14:37:54+00	2026-05-09 15:32:54+00	confirmed	retrieved
422	25나0422	5	2026-05-09 03:53:45+00	2026-05-09 05:38:45+00	confirmed	retrieved
423	85호0423	20	2026-05-09 06:19:22+00	2026-05-09 08:09:22+00	confirmed	retrieved
424	59차0424	20	2026-05-09 12:17:30+00	2026-05-09 18:44:30+00	confirmed	retrieved
425	86바0425	22	2026-05-09 09:51:35+00	2026-05-09 13:03:35+00	confirmed	retrieved
426	72타0426	20	2026-05-09 12:04:40+00	2026-05-09 13:21:40+00	confirmed	retrieved
427	27사0427	12	2026-05-09 11:41:53+00	2026-05-09 18:52:53+00	confirmed	retrieved
428	78타0428	27	2026-05-09 01:40:32+00	2026-05-09 02:49:32+00	confirmed	retrieved
429	11사0429	9	2026-05-09 22:38:12+00	2026-05-10 06:33:12+00	confirmed	retrieved
430	94자0430	14	2026-05-09 08:35:38+00	2026-05-09 10:35:38+00	confirmed	retrieved
431	66아0431	14	2026-05-09 18:47:30+00	2026-05-09 23:35:30+00	confirmed	retrieved
432	46하0432	9	2026-05-09 13:59:58+00	2026-05-09 15:16:58+00	confirmed	retrieved
433	62허0433	14	2026-05-09 20:18:28+00	2026-05-09 22:04:28+00	confirmed	retrieved
434	60아0434	6	2026-05-09 16:20:36+00	2026-05-09 21:37:36+00	confirmed	retrieved
435	43아0435	5	2026-05-09 22:39:58+00	2026-05-10 04:21:58+00	confirmed	retrieved
436	27사0436	14	2026-05-09 20:06:04+00	2026-05-09 22:21:04+00	confirmed	retrieved
437	49호0437	18	2026-05-09 23:15:33+00	2026-05-09 23:53:33+00	confirmed	retrieved
438	75사0438	4	2026-05-09 08:37:36+00	2026-05-09 11:44:36+00	confirmed	retrieved
439	86아0439	19	2026-05-09 08:12:14+00	2026-05-09 13:16:14+00	confirmed	retrieved
440	95하0440	21	2026-05-09 16:44:23+00	2026-05-09 21:29:23+00	confirmed	retrieved
441	29바0441	8	2026-05-09 10:00:52+00	2026-05-09 16:29:52+00	confirmed	retrieved
442	40타0442	18	2026-05-09 14:58:44+00	2026-05-09 15:36:44+00	confirmed	retrieved
443	88가0443	8	2026-05-09 16:07:06+00	2026-05-09 19:30:06+00	confirmed	retrieved
444	49가0444	6	2026-05-09 19:51:42+00	2026-05-09 21:09:42+00	confirmed	retrieved
445	53카0445	16	2026-05-09 22:43:21+00	2026-05-10 06:11:21+00	confirmed	retrieved
446	98카0446	2	2026-05-09 11:14:02+00	2026-05-09 13:46:02+00	confirmed	retrieved
447	47카0447	27	2026-05-09 12:40:04+00	2026-05-09 18:46:04+00	confirmed	retrieved
448	80다0448	9	2026-05-09 17:48:29+00	2026-05-09 19:31:29+00	confirmed	retrieved
449	55라0449	1	2026-05-09 20:30:05+00	2026-05-10 00:23:05+00	confirmed	retrieved
450	73사0450	20	2026-05-09 19:01:48+00	2026-05-09 19:59:48+00	confirmed	retrieved
451	49자0451	5	2026-05-09 09:07:58+00	2026-05-09 12:08:58+00	confirmed	retrieved
452	45다0452	5	2026-05-09 10:14:31+00	2026-05-09 15:26:31+00	confirmed	retrieved
453	78마0453	6	2026-05-10 21:00:46+00	2026-05-11 03:41:46+00	confirmed	retrieved
454	38타0454	6	2026-05-10 08:38:11+00	2026-05-10 13:14:11+00	confirmed	retrieved
455	82나0455	24	2026-05-10 17:49:29+00	2026-05-11 01:47:29+00	confirmed	retrieved
456	90호0456	21	2026-05-10 21:37:23+00	2026-05-11 02:13:23+00	confirmed	retrieved
457	39카0457	19	2026-05-10 15:52:49+00	2026-05-10 22:11:49+00	confirmed	retrieved
458	15차0458	10	2026-05-10 12:06:42+00	2026-05-10 17:04:42+00	confirmed	retrieved
459	34가0459	4	2026-05-10 14:00:21+00	2026-05-10 17:14:21+00	confirmed	retrieved
460	60호0460	25	2026-05-10 18:42:11+00	2026-05-10 20:26:11+00	confirmed	retrieved
461	80허0461	14	2026-05-10 14:51:34+00	2026-05-10 19:18:34+00	confirmed	retrieved
462	56자0462	7	2026-05-10 00:59:13+00	2026-05-10 07:04:13+00	confirmed	retrieved
463	92타0463	28	2026-05-10 19:40:12+00	2026-05-10 22:01:12+00	confirmed	retrieved
464	25바0464	20	2026-05-10 10:07:47+00	2026-05-10 11:44:47+00	confirmed	retrieved
465	78자0465	21	2026-05-10 19:43:34+00	2026-05-10 21:33:34+00	confirmed	retrieved
466	97가0466	1	2026-05-10 20:50:58+00	2026-05-10 22:05:58+00	confirmed	retrieved
467	82아0467	21	2026-05-10 09:44:01+00	2026-05-10 14:02:01+00	confirmed	retrieved
468	51차0468	8	2026-05-10 10:10:16+00	2026-05-10 17:47:16+00	confirmed	retrieved
469	75하0469	23	2026-05-10 13:44:22+00	2026-05-10 20:29:22+00	confirmed	retrieved
470	29카0470	14	2026-05-10 13:22:04+00	2026-05-10 16:44:04+00	confirmed	retrieved
471	76아0471	15	2026-05-10 11:57:33+00	2026-05-10 16:17:33+00	confirmed	retrieved
472	17마0472	4	2026-05-10 08:37:23+00	2026-05-10 09:11:23+00	confirmed	retrieved
473	15바0473	27	2026-05-10 19:50:53+00	2026-05-10 21:36:53+00	confirmed	retrieved
474	63마0474	4	2026-05-10 02:46:22+00	2026-05-10 06:55:22+00	confirmed	retrieved
475	60사0475	5	2026-05-10 12:28:53+00	2026-05-10 19:41:53+00	confirmed	retrieved
476	88하0476	27	2026-05-10 09:36:48+00	2026-05-10 14:03:48+00	confirmed	retrieved
477	89파0477	16	2026-05-10 13:11:15+00	2026-05-10 19:53:15+00	confirmed	retrieved
478	89파0478	5	2026-05-11 20:12:04+00	2026-05-12 01:07:04+00	confirmed	retrieved
479	14사0479	23	2026-05-11 19:51:32+00	2026-05-12 02:28:32+00	confirmed	retrieved
480	20파0480	23	2026-05-11 08:28:39+00	2026-05-11 16:09:39+00	confirmed	retrieved
481	59라0481	7	2026-05-11 12:51:28+00	2026-05-11 15:50:28+00	confirmed	retrieved
482	33하0482	27	2026-05-11 20:41:09+00	2026-05-11 22:59:09+00	confirmed	retrieved
483	78허0483	22	2026-05-11 02:29:48+00	2026-05-11 02:58:48+00	confirmed	retrieved
484	61가0484	6	2026-05-11 21:28:34+00	2026-05-11 22:00:34+00	confirmed	retrieved
485	91파0485	3	2026-05-11 19:21:43+00	2026-05-11 20:41:43+00	confirmed	retrieved
486	88다0486	15	2026-05-11 19:19:44+00	2026-05-12 00:49:44+00	confirmed	retrieved
487	54나0487	11	2026-05-11 09:34:56+00	2026-05-11 10:18:56+00	confirmed	retrieved
488	54가0488	28	2026-05-11 18:54:46+00	2026-05-11 23:43:46+00	confirmed	retrieved
489	49마0489	28	2026-05-11 15:36:23+00	2026-05-11 22:54:23+00	confirmed	retrieved
490	82카0490	27	2026-05-11 09:16:49+00	2026-05-11 14:43:49+00	confirmed	retrieved
491	86자0491	7	2026-05-11 16:05:06+00	2026-05-11 19:24:06+00	confirmed	retrieved
492	50파0492	19	2026-05-11 19:56:23+00	2026-05-11 22:29:23+00	confirmed	retrieved
493	77라0493	14	2026-05-11 11:18:32+00	2026-05-11 14:11:32+00	confirmed	retrieved
494	39바0494	19	2026-05-11 17:15:08+00	2026-05-11 20:44:08+00	confirmed	retrieved
495	40자0495	1	2026-05-11 15:13:53+00	2026-05-11 19:26:53+00	confirmed	retrieved
496	24호0496	5	2026-05-11 09:44:34+00	2026-05-11 14:04:34+00	confirmed	retrieved
497	80아0497	25	2026-05-11 14:13:11+00	2026-05-11 18:59:11+00	confirmed	retrieved
498	25타0498	5	2026-05-11 11:12:33+00	2026-05-11 16:09:33+00	confirmed	retrieved
499	44파0499	17	2026-05-11 10:10:32+00	2026-05-11 16:41:32+00	confirmed	retrieved
500	56타0500	15	2026-05-11 18:45:29+00	2026-05-12 02:12:29+00	confirmed	retrieved
501	55바0501	8	2026-05-11 18:14:45+00	2026-05-11 19:44:45+00	confirmed	retrieved
502	75아0502	6	2026-05-11 08:23:48+00	2026-05-11 15:16:48+00	confirmed	retrieved
503	98허0503	18	2026-05-11 10:51:55+00	2026-05-11 12:33:55+00	confirmed	retrieved
504	50아0504	14	2026-05-11 20:00:47+00	2026-05-11 22:33:47+00	confirmed	retrieved
505	71자0505	26	2026-05-11 08:10:02+00	2026-05-11 12:57:02+00	confirmed	retrieved
506	34사0506	28	2026-05-11 08:14:47+00	2026-05-11 13:17:47+00	confirmed	retrieved
507	23타0507	15	2026-05-11 18:31:47+00	2026-05-12 01:45:47+00	confirmed	retrieved
508	84나0508	2	2026-05-11 08:37:27+00	2026-05-11 10:18:27+00	confirmed	retrieved
509	87허0509	17	2026-05-11 13:49:53+00	2026-05-11 17:18:53+00	confirmed	retrieved
510	23바0510	16	2026-05-11 12:15:22+00	2026-05-11 17:28:22+00	confirmed	retrieved
511	23다0511	1	2026-05-12 22:01:34+00	2026-05-13 01:34:34+00	confirmed	retrieved
512	53마0512	14	2026-05-12 07:45:59+00	2026-05-12 12:13:59+00	confirmed	retrieved
513	56카0513	5	2026-05-12 18:12:58+00	2026-05-12 19:24:58+00	confirmed	retrieved
514	34허0514	25	2026-05-12 18:19:10+00	2026-05-12 20:40:10+00	confirmed	retrieved
515	70사0515	2	2026-05-12 10:46:31+00	2026-05-12 17:17:31+00	confirmed	retrieved
516	66다0516	24	2026-05-12 08:28:20+00	2026-05-12 11:50:20+00	confirmed	retrieved
517	86다0517	11	2026-05-12 21:38:23+00	2026-05-13 04:11:23+00	confirmed	retrieved
518	46하0518	26	2026-05-12 09:36:34+00	2026-05-12 12:12:34+00	confirmed	retrieved
519	62하0519	5	2026-05-12 19:42:03+00	2026-05-13 01:55:03+00	confirmed	retrieved
520	65호0520	27	2026-05-12 17:06:52+00	2026-05-13 01:06:52+00	confirmed	retrieved
521	82자0521	8	2026-05-12 02:19:47+00	2026-05-12 03:29:47+00	confirmed	retrieved
522	62마0522	9	2026-05-12 18:22:38+00	2026-05-12 19:02:38+00	confirmed	retrieved
523	95사0523	20	2026-05-12 08:07:03+00	2026-05-12 13:13:03+00	confirmed	retrieved
524	49카0524	24	2026-05-12 14:28:04+00	2026-05-12 21:45:04+00	confirmed	retrieved
525	27마0525	16	2026-05-12 15:57:21+00	2026-05-12 22:24:21+00	confirmed	retrieved
526	97마0526	18	2026-05-12 22:11:13+00	2026-05-13 00:52:13+00	confirmed	retrieved
527	60자0527	17	2026-05-12 12:42:42+00	2026-05-12 13:21:42+00	confirmed	retrieved
528	73카0528	15	2026-05-12 15:26:22+00	2026-05-12 20:56:22+00	confirmed	retrieved
529	15차0529	14	2026-05-12 18:08:24+00	2026-05-13 01:49:24+00	confirmed	retrieved
530	22호0530	5	2026-05-12 19:04:16+00	2026-05-13 00:03:16+00	confirmed	retrieved
531	68마0531	5	2026-05-12 08:28:15+00	2026-05-12 11:16:15+00	confirmed	retrieved
532	63허0532	27	2026-05-12 12:27:51+00	2026-05-12 17:44:51+00	confirmed	retrieved
533	46사0533	20	2026-05-12 11:45:36+00	2026-05-12 18:46:36+00	confirmed	retrieved
534	98타0534	13	2026-05-12 12:05:29+00	2026-05-12 14:04:29+00	confirmed	retrieved
535	76카0535	4	2026-05-12 16:28:35+00	2026-05-12 20:46:35+00	confirmed	retrieved
536	63가0536	6	2026-05-12 21:59:34+00	2026-05-13 05:53:34+00	confirmed	retrieved
537	48마0537	28	2026-05-12 11:56:33+00	2026-05-12 19:04:33+00	confirmed	retrieved
538	62하0538	12	2026-05-12 13:45:48+00	2026-05-12 18:27:48+00	confirmed	retrieved
539	66아0539	21	2026-05-12 08:46:58+00	2026-05-12 10:58:58+00	confirmed	retrieved
540	89아0540	19	2026-05-12 17:58:08+00	2026-05-12 19:31:08+00	confirmed	retrieved
541	98가0541	8	2026-05-12 11:02:27+00	2026-05-12 16:26:27+00	confirmed	retrieved
542	41라0542	20	2026-05-12 13:40:27+00	2026-05-12 18:58:27+00	confirmed	retrieved
543	45라0543	25	2026-05-13 18:15:30+00	2026-05-13 21:57:30+00	confirmed	retrieved
544	20나0544	18	2026-05-13 10:48:51+00	2026-05-13 15:35:51+00	confirmed	retrieved
545	92라0545	15	2026-05-13 08:30:52+00	2026-05-13 12:04:52+00	confirmed	retrieved
546	37타0546	7	2026-05-13 22:31:15+00	2026-05-14 01:19:15+00	confirmed	retrieved
547	93아0547	2	2026-05-13 19:51:33+00	2026-05-13 20:22:33+00	confirmed	retrieved
548	74가0548	27	2026-05-13 23:12:17+00	2026-05-14 00:58:17+00	confirmed	retrieved
549	40타0549	27	2026-05-13 19:18:15+00	2026-05-14 00:17:15+00	confirmed	retrieved
550	43마0550	27	2026-05-13 10:14:00+00	2026-05-13 17:32:00+00	confirmed	retrieved
551	41나0551	9	2026-05-13 20:51:44+00	2026-05-14 03:07:44+00	confirmed	retrieved
552	30허0552	3	2026-05-13 17:12:01+00	2026-05-13 20:53:01+00	confirmed	retrieved
553	46허0553	26	2026-05-13 15:15:39+00	2026-05-13 21:05:39+00	confirmed	retrieved
554	26허0554	28	2026-05-13 21:27:35+00	2026-05-13 23:16:35+00	confirmed	retrieved
555	43하0555	25	2026-05-13 01:49:55+00	2026-05-13 02:11:55+00	confirmed	retrieved
556	86다0556	24	2026-05-13 15:27:05+00	2026-05-13 19:51:05+00	confirmed	retrieved
557	40가0557	18	2026-05-13 20:47:27+00	2026-05-14 03:38:27+00	confirmed	retrieved
558	83마0558	18	2026-05-13 11:02:34+00	2026-05-13 14:54:34+00	confirmed	retrieved
559	15호0559	2	2026-05-13 15:16:44+00	2026-05-13 19:35:44+00	confirmed	retrieved
560	10사0560	21	2026-05-13 06:07:47+00	2026-05-13 10:08:47+00	confirmed	retrieved
561	99바0561	14	2026-05-13 10:56:39+00	2026-05-13 16:08:39+00	confirmed	retrieved
562	35타0562	25	2026-05-13 12:15:19+00	2026-05-13 17:31:19+00	confirmed	retrieved
563	60차0563	16	2026-05-13 17:33:34+00	2026-05-13 19:16:34+00	confirmed	retrieved
564	85나0564	6	2026-05-13 08:25:48+00	2026-05-13 09:32:48+00	confirmed	retrieved
565	13파0565	3	2026-05-13 14:43:07+00	2026-05-13 20:24:07+00	confirmed	retrieved
566	65허0566	22	2026-05-13 21:30:09+00	2026-05-14 03:05:09+00	confirmed	retrieved
567	16마0567	11	2026-05-13 18:46:23+00	2026-05-13 20:15:23+00	confirmed	retrieved
568	20자0568	11	2026-05-13 09:28:12+00	2026-05-13 10:43:12+00	confirmed	retrieved
569	51허0569	14	2026-05-13 11:48:25+00	2026-05-13 16:21:25+00	confirmed	retrieved
570	22허0570	4	2026-05-13 03:38:52+00	2026-05-13 09:48:52+00	confirmed	retrieved
571	73허0571	4	2026-05-13 21:57:34+00	2026-05-14 02:25:34+00	confirmed	retrieved
572	60사0572	12	2026-05-13 15:33:54+00	2026-05-13 18:53:54+00	confirmed	retrieved
573	66나0573	13	2026-05-13 19:53:05+00	2026-05-13 22:42:05+00	confirmed	retrieved
574	28사0574	15	2026-05-13 21:36:47+00	2026-05-14 05:35:47+00	confirmed	retrieved
575	31카0575	26	2026-05-13 20:24:21+00	2026-05-14 02:17:21+00	confirmed	retrieved
576	98라0576	3	2026-05-13 12:41:49+00	2026-05-13 14:47:49+00	confirmed	retrieved
577	39카0577	12	2026-05-13 19:52:33+00	2026-05-14 03:38:33+00	confirmed	retrieved
578	80나0578	11	2026-05-14 10:42:09+00	2026-05-14 13:17:09+00	confirmed	retrieved
579	98나0579	27	2026-05-14 17:54:42+00	2026-05-14 18:56:42+00	confirmed	retrieved
580	15호0580	9	2026-05-14 12:40:04+00	2026-05-14 15:15:04+00	confirmed	retrieved
581	83파0581	13	2026-05-14 12:13:58+00	2026-05-14 17:59:58+00	confirmed	retrieved
582	86카0582	10	2026-05-14 17:46:11+00	2026-05-15 01:29:11+00	confirmed	retrieved
583	33라0583	2	2026-05-14 09:51:17+00	2026-05-14 14:15:17+00	confirmed	retrieved
584	92하0584	3	2026-05-14 21:24:10+00	2026-05-15 04:08:10+00	confirmed	retrieved
585	35자0585	23	2026-05-14 00:51:05+00	2026-05-14 02:21:05+00	confirmed	retrieved
586	68라0586	13	2026-05-14 16:16:41+00	2026-05-15 00:04:41+00	confirmed	retrieved
587	59차0587	28	2026-05-14 08:39:09+00	2026-05-14 10:11:09+00	confirmed	retrieved
588	43가0588	17	2026-05-14 12:00:56+00	2026-05-14 13:32:56+00	confirmed	retrieved
589	36허0589	23	2026-05-14 20:57:22+00	2026-05-14 22:04:22+00	confirmed	retrieved
590	37자0590	3	2026-05-14 07:58:56+00	2026-05-14 12:03:56+00	confirmed	retrieved
591	30바0591	16	2026-05-14 07:10:32+00	2026-05-14 13:09:32+00	confirmed	retrieved
592	11아0592	28	2026-05-14 19:20:46+00	2026-05-14 22:34:46+00	confirmed	retrieved
593	64차0593	25	2026-05-14 07:15:23+00	2026-05-14 14:32:23+00	confirmed	retrieved
594	60마0594	4	2026-05-14 18:41:44+00	2026-05-15 01:02:44+00	confirmed	retrieved
595	68가0595	6	2026-05-14 22:12:45+00	2026-05-15 03:43:45+00	confirmed	retrieved
596	79카0596	20	2026-05-14 15:12:11+00	2026-05-14 17:22:11+00	confirmed	retrieved
597	61사0597	17	2026-05-14 20:20:56+00	2026-05-15 04:12:56+00	confirmed	retrieved
598	86다0598	16	2026-05-14 13:52:08+00	2026-05-14 18:20:08+00	confirmed	retrieved
599	45자0599	1	2026-05-14 07:01:11+00	2026-05-14 11:50:11+00	confirmed	retrieved
600	73차0600	20	2026-05-14 08:45:49+00	2026-05-14 12:44:49+00	confirmed	retrieved
601	68바0601	8	2026-05-14 19:18:46+00	2026-05-14 22:00:46+00	confirmed	retrieved
602	39타0602	6	2026-05-14 06:15:03+00	2026-05-14 10:38:03+00	confirmed	retrieved
603	27라0603	8	2026-05-14 18:34:09+00	2026-05-14 19:09:09+00	confirmed	retrieved
604	64카0604	16	2026-05-14 08:04:08+00	2026-05-14 10:19:08+00	confirmed	retrieved
605	15호0605	18	2026-05-14 13:07:14+00	2026-05-14 14:28:14+00	confirmed	retrieved
606	62카0606	27	2026-05-14 13:57:21+00	2026-05-14 16:35:21+00	confirmed	retrieved
607	27호0607	22	2026-05-14 21:32:33+00	2026-05-15 00:10:33+00	confirmed	retrieved
608	97마0608	12	2026-05-14 19:24:45+00	2026-05-14 20:31:45+00	confirmed	retrieved
609	93가0609	22	2026-05-14 10:24:28+00	2026-05-14 14:33:28+00	confirmed	retrieved
610	87마0610	23	2026-05-15 18:12:56+00	2026-05-15 22:12:56+00	confirmed	retrieved
611	27카0611	19	2026-05-15 18:19:50+00	2026-05-15 21:04:50+00	confirmed	retrieved
612	28나0612	6	2026-05-15 07:22:38+00	2026-05-15 10:57:38+00	confirmed	retrieved
613	38나0613	13	2026-05-15 10:35:35+00	2026-05-15 16:12:35+00	confirmed	retrieved
614	98하0614	10	2026-05-15 20:42:17+00	2026-05-16 03:37:17+00	confirmed	retrieved
615	45허0615	6	2026-05-15 05:39:04+00	2026-05-15 13:05:04+00	confirmed	retrieved
616	84마0616	18	2026-05-15 19:58:51+00	2026-05-15 23:47:51+00	confirmed	retrieved
617	69사0617	9	2026-05-15 09:41:18+00	2026-05-15 16:23:18+00	confirmed	retrieved
618	44나0618	11	2026-05-15 18:44:55+00	2026-05-16 01:58:55+00	confirmed	retrieved
619	78파0619	3	2026-05-15 18:43:40+00	2026-05-15 20:33:40+00	confirmed	retrieved
620	40타0620	22	2026-05-15 08:21:56+00	2026-05-15 13:46:56+00	confirmed	retrieved
621	68카0621	7	2026-05-15 12:03:50+00	2026-05-15 15:54:50+00	confirmed	retrieved
622	60라0622	20	2026-05-15 08:50:45+00	2026-05-15 11:35:45+00	confirmed	retrieved
623	15다0623	17	2026-05-15 22:23:01+00	2026-05-16 00:01:01+00	confirmed	retrieved
624	58허0624	6	2026-05-15 18:18:59+00	2026-05-15 23:45:59+00	confirmed	retrieved
625	95아0625	26	2026-05-16 08:28:37+00	2026-05-16 14:35:37+00	confirmed	retrieved
626	46다0626	24	2026-05-16 18:40:59+00	2026-05-16 20:00:59+00	confirmed	retrieved
627	73가0627	21	2026-05-16 14:00:01+00	2026-05-16 17:10:01+00	confirmed	retrieved
628	80라0628	11	2026-05-16 09:49:02+00	2026-05-16 16:30:02+00	confirmed	retrieved
629	23가0629	10	2026-05-16 20:47:45+00	2026-05-16 21:34:45+00	confirmed	retrieved
630	38나0630	23	2026-05-16 07:36:48+00	2026-05-16 12:24:48+00	confirmed	retrieved
631	43호0631	11	2026-05-16 08:00:46+00	2026-05-16 09:38:46+00	confirmed	retrieved
632	16호0632	21	2026-05-16 10:49:28+00	2026-05-16 11:26:28+00	confirmed	retrieved
633	39파0633	7	2026-05-16 01:33:45+00	2026-05-16 07:39:45+00	confirmed	retrieved
634	56파0634	26	2026-05-16 21:29:04+00	2026-05-17 04:39:04+00	confirmed	retrieved
635	28차0635	21	2026-05-16 06:05:00+00	2026-05-16 13:48:00+00	confirmed	retrieved
636	57다0636	7	2026-05-16 09:12:01+00	2026-05-16 11:56:01+00	confirmed	retrieved
637	53다0637	9	2026-05-16 14:57:53+00	2026-05-16 16:00:53+00	confirmed	retrieved
638	53바0638	26	2026-05-16 13:10:13+00	2026-05-16 19:36:13+00	confirmed	retrieved
639	67바0639	5	2026-05-16 21:02:17+00	2026-05-17 01:53:17+00	confirmed	retrieved
640	41차0640	7	2026-05-16 05:16:22+00	2026-05-16 08:02:22+00	confirmed	retrieved
641	67라0641	13	2026-05-17 09:37:56+00	2026-05-17 14:36:56+00	confirmed	retrieved
642	42사0642	4	2026-05-17 08:41:31+00	2026-05-17 10:08:31+00	confirmed	retrieved
643	23사0643	21	2026-05-17 20:05:26+00	2026-05-18 01:18:26+00	confirmed	retrieved
644	46아0644	27	2026-05-17 09:27:38+00	2026-05-17 16:04:38+00	confirmed	retrieved
645	79가0645	28	2026-05-17 12:30:04+00	2026-05-17 15:02:04+00	confirmed	retrieved
646	69자0646	16	2026-05-17 13:27:53+00	2026-05-17 20:22:53+00	confirmed	retrieved
647	88타0647	27	2026-05-17 14:33:17+00	2026-05-17 17:32:17+00	confirmed	retrieved
648	40바0648	19	2026-05-17 08:34:21+00	2026-05-17 15:15:21+00	confirmed	retrieved
649	20사0649	11	2026-05-17 21:05:59+00	2026-05-17 23:42:59+00	confirmed	retrieved
650	47사0650	20	2026-05-17 18:17:25+00	2026-05-17 19:54:25+00	confirmed	retrieved
651	87자0651	25	2026-05-17 17:14:33+00	2026-05-17 21:46:33+00	confirmed	retrieved
652	59하0652	7	2026-05-17 19:08:29+00	2026-05-18 00:56:29+00	confirmed	retrieved
653	67자0653	7	2026-05-17 19:26:30+00	2026-05-18 01:25:30+00	confirmed	retrieved
654	58하0654	1	2026-05-17 16:23:43+00	2026-05-17 19:47:43+00	confirmed	retrieved
655	40바0655	8	2026-05-17 23:59:25+00	2026-05-18 01:00:25+00	confirmed	retrieved
656	44허0656	14	2026-05-17 19:30:29+00	2026-05-17 20:56:29+00	confirmed	retrieved
657	77마0657	4	2026-05-17 20:21:01+00	2026-05-18 03:31:01+00	confirmed	retrieved
658	72카0658	28	2026-05-17 08:00:40+00	2026-05-17 09:50:40+00	confirmed	retrieved
659	94나0659	21	2026-05-17 10:21:01+00	2026-05-17 15:25:01+00	confirmed	retrieved
660	46아0660	13	2026-05-17 17:10:30+00	2026-05-18 01:07:30+00	confirmed	retrieved
661	99파0661	12	2026-05-17 12:16:34+00	2026-05-17 16:50:34+00	confirmed	retrieved
662	78타0662	8	2026-05-17 23:20:40+00	2026-05-18 06:33:40+00	confirmed	retrieved
663	39자0663	4	2026-05-17 12:09:03+00	2026-05-17 13:58:03+00	confirmed	retrieved
664	48라0664	17	2026-05-17 10:58:07+00	2026-05-17 15:30:07+00	confirmed	retrieved
665	91바0665	1	2026-05-17 12:17:54+00	2026-05-17 15:36:54+00	confirmed	retrieved
666	10차0666	10	2026-05-17 16:07:06+00	2026-05-17 21:07:06+00	confirmed	retrieved
667	25호0667	8	2026-05-17 10:46:36+00	2026-05-17 15:06:36+00	confirmed	retrieved
668	89허0668	5	2026-05-18 00:51:12+00	2026-05-18 06:43:12+00	confirmed	retrieved
669	36허0669	20	2026-05-18 17:38:51+00	2026-05-18 21:56:51+00	confirmed	retrieved
670	55하0670	25	2026-05-18 18:54:07+00	2026-05-18 22:09:07+00	confirmed	retrieved
671	40바0671	24	2026-05-18 15:44:27+00	2026-05-18 22:43:27+00	confirmed	retrieved
672	58카0672	2	2026-05-18 18:20:35+00	2026-05-19 00:09:35+00	confirmed	retrieved
673	20카0673	28	2026-05-18 19:35:38+00	2026-05-18 22:02:38+00	confirmed	retrieved
674	80바0674	19	2026-05-18 19:18:14+00	2026-05-18 19:49:14+00	confirmed	retrieved
675	33바0675	7	2026-05-18 08:30:03+00	2026-05-18 13:01:03+00	confirmed	retrieved
676	52파0676	4	2026-05-18 16:42:50+00	2026-05-18 23:24:50+00	confirmed	retrieved
677	39라0677	5	2026-05-18 20:39:39+00	2026-05-19 03:53:39+00	confirmed	retrieved
678	22허0678	3	2026-05-18 09:40:18+00	2026-05-18 13:05:18+00	confirmed	retrieved
679	45하0679	15	2026-05-18 14:14:11+00	2026-05-18 14:40:11+00	confirmed	retrieved
680	49하0680	12	2026-05-18 09:03:14+00	2026-05-18 09:49:14+00	confirmed	retrieved
681	44파0681	14	2026-05-18 08:18:01+00	2026-05-18 10:45:01+00	confirmed	retrieved
682	83가0682	2	2026-05-18 14:33:23+00	2026-05-18 21:24:23+00	confirmed	retrieved
683	71차0683	9	2026-05-18 07:13:46+00	2026-05-18 12:21:46+00	confirmed	retrieved
684	27호0684	17	2026-05-18 17:49:37+00	2026-05-18 22:43:37+00	confirmed	retrieved
685	11바0685	27	2026-05-18 08:32:02+00	2026-05-18 13:37:02+00	confirmed	retrieved
686	14나0686	19	2026-05-18 15:49:20+00	2026-05-18 17:10:20+00	confirmed	retrieved
687	83허0687	6	2026-05-18 09:02:53+00	2026-05-18 10:57:53+00	confirmed	retrieved
688	44하0688	13	2026-05-18 17:43:18+00	2026-05-18 19:33:18+00	confirmed	retrieved
689	65아0689	11	2026-05-18 10:42:50+00	2026-05-18 12:42:50+00	confirmed	retrieved
690	77마0690	10	2026-05-18 17:53:31+00	2026-05-19 00:37:31+00	confirmed	retrieved
691	25바0691	13	2026-05-18 18:00:59+00	2026-05-18 20:00:59+00	confirmed	retrieved
692	17하0692	10	2026-05-18 19:45:12+00	2026-05-19 02:14:12+00	confirmed	retrieved
693	79카0693	23	2026-05-18 21:05:02+00	2026-05-18 23:52:02+00	confirmed	retrieved
694	61차0694	19	2026-05-18 11:19:32+00	2026-05-18 14:41:32+00	confirmed	retrieved
695	97파0695	24	2026-05-18 14:26:23+00	2026-05-18 17:23:23+00	confirmed	retrieved
696	48차0696	15	2026-05-18 12:05:15+00	2026-05-18 12:25:15+00	confirmed	retrieved
697	50가0697	20	2026-05-19 13:56:53+00	2026-05-19 21:30:53+00	confirmed	retrieved
698	76하0698	4	2026-05-19 07:34:26+00	2026-05-19 11:03:26+00	confirmed	retrieved
699	77마0699	19	2026-05-19 20:16:34+00	2026-05-20 04:15:34+00	confirmed	retrieved
700	32차0700	10	2026-05-19 11:33:52+00	2026-05-19 14:06:52+00	confirmed	retrieved
701	38다0701	23	2026-05-19 12:42:22+00	2026-05-19 17:45:22+00	confirmed	retrieved
702	34차0702	28	2026-05-19 09:13:44+00	2026-05-19 11:14:44+00	confirmed	retrieved
703	13가0703	6	2026-05-19 18:56:49+00	2026-05-19 19:27:49+00	confirmed	retrieved
704	83가0704	23	2026-05-19 20:06:20+00	2026-05-20 01:34:20+00	confirmed	retrieved
705	12차0705	7	2026-05-19 08:59:15+00	2026-05-19 10:59:15+00	confirmed	retrieved
706	89바0706	11	2026-05-19 21:26:24+00	2026-05-20 00:15:24+00	confirmed	retrieved
707	14가0707	16	2026-05-19 21:29:34+00	2026-05-20 04:57:34+00	confirmed	retrieved
708	71카0708	13	2026-05-19 08:32:36+00	2026-05-19 11:15:36+00	confirmed	retrieved
709	72차0709	8	2026-05-19 19:50:22+00	2026-05-19 23:15:22+00	confirmed	retrieved
710	19아0710	6	2026-05-19 16:34:40+00	2026-05-19 18:26:40+00	confirmed	retrieved
711	58파0711	22	2026-05-19 14:31:45+00	2026-05-19 16:17:45+00	confirmed	retrieved
712	37다0712	15	2026-05-19 17:10:51+00	2026-05-19 18:38:51+00	confirmed	retrieved
713	18타0713	24	2026-05-19 09:52:24+00	2026-05-19 14:54:24+00	confirmed	retrieved
714	13카0714	23	2026-05-19 14:47:25+00	2026-05-19 16:32:25+00	confirmed	retrieved
715	74아0715	6	2026-05-19 12:50:57+00	2026-05-19 14:39:57+00	confirmed	retrieved
716	12라0716	24	2026-05-19 19:47:07+00	2026-05-19 23:44:07+00	confirmed	retrieved
717	45허0717	16	2026-05-19 11:28:42+00	2026-05-19 14:14:42+00	confirmed	retrieved
718	92나0718	24	2026-05-19 19:55:42+00	2026-05-20 00:49:42+00	confirmed	retrieved
719	23자0719	24	2026-05-19 15:29:50+00	2026-05-19 19:08:50+00	confirmed	retrieved
720	48하0720	14	2026-05-19 23:47:31+00	2026-05-20 03:55:31+00	confirmed	retrieved
721	78바0721	27	2026-05-19 20:32:07+00	2026-05-19 21:08:07+00	confirmed	retrieved
722	54자0722	9	2026-05-19 17:40:46+00	2026-05-19 22:33:46+00	confirmed	retrieved
723	92차0723	5	2026-05-19 13:33:11+00	2026-05-19 17:48:11+00	confirmed	retrieved
724	66허0724	11	2026-05-19 15:26:22+00	2026-05-19 23:18:22+00	confirmed	retrieved
725	67다0725	26	2026-05-19 10:13:54+00	2026-05-19 17:38:54+00	confirmed	retrieved
726	53허0726	7	2026-05-19 19:09:02+00	2026-05-19 23:22:02+00	confirmed	retrieved
727	51아0727	25	2026-05-19 16:43:50+00	2026-05-19 22:07:50+00	confirmed	retrieved
728	50파0728	18	2026-05-20 23:45:12+00	2026-05-21 00:27:11.789905+00	confirmed	retrieved
729	26나0729	28	2026-05-20 16:21:08+00	2026-05-20 23:51:08+00	confirmed	retrieved
730	50호0730	13	2026-05-20 09:00:35+00	2026-05-20 13:37:35+00	confirmed	retrieved
731	43호0731	11	2026-05-20 10:32:29+00	2026-05-20 12:11:29+00	confirmed	retrieved
732	34가0732	23	2026-05-20 19:43:21+00	2026-05-20 21:12:21+00	confirmed	retrieved
733	79자0733	16	2026-05-20 15:35:16+00	2026-05-20 22:58:16+00	confirmed	retrieved
734	11하0734	25	2026-05-20 09:18:31+00	2026-05-20 13:11:31+00	confirmed	retrieved
735	59하0735	26	2026-05-20 14:30:39+00	2026-05-20 17:46:39+00	confirmed	retrieved
736	65자0736	9	2026-05-20 07:50:23+00	2026-05-20 10:42:23+00	confirmed	retrieved
737	64마0737	18	2026-05-20 19:20:19+00	2026-05-21 00:37:11.789905+00	confirmed	retrieved
738	81가0738	19	2026-05-20 07:36:42+00	2026-05-20 11:33:42+00	confirmed	retrieved
739	54자0739	23	2026-05-20 07:29:47+00	2026-05-20 07:53:47+00	confirmed	retrieved
740	83가0740	22	2026-05-20 07:41:56+00	2026-05-20 15:18:56+00	confirmed	retrieved
741	63사0741	22	2026-05-20 18:02:01+00	2026-05-20 21:32:01+00	confirmed	retrieved
742	31카0742	25	2026-05-20 19:35:00+00	2026-05-21 00:03:11.789905+00	confirmed	retrieved
743	51호0743	9	2026-05-20 17:25:52+00	2026-05-20 20:15:52+00	confirmed	retrieved
744	66타0744	2	2026-05-20 14:40:07+00	2026-05-20 20:16:07+00	confirmed	retrieved
745	78카0745	10	2026-05-20 19:01:29+00	2026-05-20 20:15:29+00	confirmed	retrieved
746	33가0746	8	2026-05-20 08:53:14+00	2026-05-20 14:13:14+00	confirmed	retrieved
747	66사0747	8	2026-05-20 16:55:11+00	2026-05-20 20:13:11+00	confirmed	retrieved
748	68자0748	16	2026-05-20 13:18:09+00	2026-05-20 16:40:09+00	confirmed	retrieved
749	24하0749	27	2026-05-20 18:48:35+00	2026-05-20 20:20:35+00	confirmed	retrieved
750	43호0750	12	2026-05-20 11:31:47+00	2026-05-20 17:24:47+00	confirmed	retrieved
751	38타0751	15	2026-05-20 23:08:51+00	2026-05-21 00:39:51+00	confirmed	retrieved
752	68사0752	6	2026-05-20 17:24:01+00	2026-05-20 21:15:01+00	confirmed	retrieved
753	61허0753	11	2026-05-20 10:27:43+00	2026-05-20 16:02:43+00	confirmed	retrieved
754	11바0754	22	2026-05-20 20:17:28+00	2026-05-21 00:05:11.789905+00	confirmed	retrieved
755	87가0755	11	2026-05-20 19:14:09+00	2026-05-21 00:06:11.789905+00	confirmed	retrieved
756	72바0756	22	2026-05-20 17:41:58+00	2026-05-20 22:45:58+00	confirmed	retrieved
757	52차0757	28	2026-05-20 20:01:54+00	2026-05-21 00:23:11.789905+00	confirmed	retrieved
758	76아0758	17	2026-05-20 20:37:05+00	2026-05-20 23:22:05+00	confirmed	retrieved
759	67가0759	16	2026-05-20 10:07:49+00	2026-05-20 12:12:49+00	confirmed	retrieved
760	49하0760	20	2026-05-20 11:41:30+00	2026-05-20 14:41:30+00	confirmed	retrieved
761	23차0761	2	2026-05-18 22:37:06+00	\N	confirmed	parked
762	60마0762	3	2026-05-19 08:24:59+00	\N	confirmed	parked
763	19아0763	4	2026-05-18 17:12:02+00	\N	confirmed	parked
764	52카0764	6	2026-05-19 07:09:12+00	\N	confirmed	parked
765	55사0765	7	2026-05-16 22:30:52+00	\N	confirmed	parked
766	95카0766	8	2026-05-19 13:39:55+00	\N	confirmed	parked
767	67파0767	10	2026-05-15 17:19:34+00	\N	confirmed	parked
768	34라0768	13	2026-05-20 12:25:36+00	\N	confirmed	parked
769	80바0769	14	2026-05-17 12:02:05+00	\N	confirmed	parked
770	15가0770	15	2026-05-20 01:57:11.789905+00	\N	confirmed	parked
771	76다0771	18	2026-05-18 21:08:01+00	\N	confirmed	parked
772	46파0772	19	2026-05-20 20:35:49+00	\N	confirmed	parked
773	42파0773	21	2026-05-15 10:48:41+00	\N	confirmed	parked
774	27아0774	23	2026-05-19 12:31:15+00	\N	confirmed	parked
775	74타0775	25	2026-05-19 09:16:33+00	\N	confirmed	parked
776	22바0776	28	2026-05-20 12:59:56+00	\N	confirmed	parked
777	99라0777	\N	2026-05-18 08:11:00+00	\N	rejected	unassigned
778	11호0778	\N	2026-05-11 10:36:00+00	\N	rejected	unassigned
779	36바0779	\N	2026-04-29 10:21:00+00	\N	rejected	unassigned
780	29하0780	\N	2026-05-21 19:29:00+00	\N	rejected	unassigned
781	78바0781	\N	2026-05-05 16:25:00+00	\N	rejected	unassigned
782	90카0782	\N	2026-05-07 14:10:00+00	\N	rejected	unassigned
\.


--
-- Data for Name: parking_slot; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.parking_slot (id, slot_code, apriltag_id, status) FROM stdin;
1	P1-1	10	available
5	P1-5	14	available
9	P2-2	23	available
11	P2-4	25	available
12	P2-5	26	available
16	P3-2	29	available
17	P3-3	30	available
20	P3-6	33	available
22	P4-1	42	available
24	P4-3	44	available
26	P4-5	46	available
27	P4-6	47	available
2	P1-2	11	occupied
3	P1-3	12	occupied
4	P1-4	13	occupied
6	P1-6	15	occupied
7	P1-7	1	occupied
8	P2-1	22	occupied
10	P2-3	24	occupied
13	P2-6	27	occupied
14	P2-7	7	occupied
15	P3-1	28	occupied
18	P3-4	31	occupied
19	P3-5	32	occupied
21	P3-7	34	occupied
23	P4-2	43	occupied
25	P4-4	45	occupied
28	P4-7	48	occupied
\.


--
-- Data for Name: robot; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.robot (id, robot_code, status, current_node_id, pair_id, robot_role) FROM stdin;
1	robot1	offline	6	2	leader
2	robot2	offline	6	1	follower
\.


--
-- Data for Name: robot_location_log; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.robot_location_log ("time", robot_id, pos_x, pos_y, heading) FROM stdin;
\.


--
-- Data for Name: robot_status_log; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.robot_status_log ("time", robot_id, status, task_id) FROM stdin;
\.


--
-- Data for Name: robot_task; Type: TABLE DATA; Schema: public; Owner: apro
--

COPY public.robot_task (id, robot_id, record_id, task_type, destination, seq, path, status, order_id, order_update_id, started_at, completed_at, created_at) FROM stdin;
1	1	751	move	entry	1	\N	done	\N	0	2026-05-20 23:08:51+00	2026-05-20 23:09:51+00	2026-05-21 00:57:11.766984+00
2	1	751	lift	\N	2	\N	done	\N	1	2026-05-20 23:09:51+00	2026-05-20 23:10:11+00	2026-05-21 00:57:11.766984+00
3	1	751	move	slot	3	\N	done	\N	2	2026-05-20 23:10:11+00	2026-05-20 23:11:41+00	2026-05-21 00:57:11.766984+00
4	1	751	lower	\N	4	\N	done	\N	3	2026-05-20 23:11:41+00	2026-05-20 23:12:01+00	2026-05-21 00:57:11.766984+00
5	2	751	move	slot	5	\N	done	\N	4	2026-05-21 00:35:41+00	2026-05-21 00:37:01+00	2026-05-21 00:57:11.766984+00
6	2	751	lift	\N	6	\N	done	\N	5	2026-05-21 00:37:01+00	2026-05-21 00:37:21+00	2026-05-21 00:57:11.766984+00
7	2	751	move	exit	7	\N	done	\N	6	2026-05-21 00:37:21+00	2026-05-21 00:38:31+00	2026-05-21 00:57:11.766984+00
8	2	751	lower	\N	8	\N	done	\N	7	2026-05-21 00:38:31+00	2026-05-21 00:38:51+00	2026-05-21 00:57:11.766984+00
9	2	751	move	standby	9	\N	done	\N	8	2026-05-21 00:38:51+00	2026-05-21 00:39:51+00	2026-05-21 00:57:11.766984+00
10	2	737	move	entry	1	\N	done	\N	9	2026-05-20 19:20:19+00	2026-05-20 19:21:19+00	2026-05-21 00:57:11.766984+00
11	2	737	lift	\N	2	\N	done	\N	10	2026-05-20 19:21:19+00	2026-05-20 19:21:39+00	2026-05-21 00:57:11.766984+00
12	2	737	move	slot	3	\N	done	\N	11	2026-05-20 19:21:39+00	2026-05-20 19:23:09+00	2026-05-21 00:57:11.766984+00
13	2	737	lower	\N	4	\N	done	\N	12	2026-05-20 19:23:09+00	2026-05-20 19:23:29+00	2026-05-21 00:57:11.766984+00
14	2	737	move	slot	5	\N	done	\N	13	2026-05-21 00:33:01.789905+00	2026-05-21 00:34:21.789905+00	2026-05-21 00:57:11.766984+00
15	2	737	lift	\N	6	\N	done	\N	14	2026-05-21 00:34:21.789905+00	2026-05-21 00:34:41.789905+00	2026-05-21 00:57:11.766984+00
16	2	737	move	exit	7	\N	done	\N	15	2026-05-21 00:34:41.789905+00	2026-05-21 00:35:51.789905+00	2026-05-21 00:57:11.766984+00
17	2	737	lower	\N	8	\N	done	\N	16	2026-05-21 00:35:51.789905+00	2026-05-21 00:36:11.789905+00	2026-05-21 00:57:11.766984+00
18	2	737	move	standby	9	\N	done	\N	17	2026-05-21 00:36:11.789905+00	2026-05-21 00:37:11.789905+00	2026-05-21 00:57:11.766984+00
19	2	728	move	entry	1	\N	done	\N	18	2026-05-20 23:45:12+00	2026-05-20 23:46:12+00	2026-05-21 00:57:11.766984+00
20	2	728	lift	\N	2	\N	done	\N	19	2026-05-20 23:46:12+00	2026-05-20 23:46:32+00	2026-05-21 00:57:11.766984+00
21	2	728	move	slot	3	\N	done	\N	20	2026-05-20 23:46:32+00	2026-05-20 23:48:02+00	2026-05-21 00:57:11.766984+00
22	2	728	lower	\N	4	\N	done	\N	21	2026-05-20 23:48:02+00	2026-05-20 23:48:22+00	2026-05-21 00:57:11.766984+00
23	1	728	move	slot	5	\N	done	\N	22	2026-05-21 00:23:01.789905+00	2026-05-21 00:24:21.789905+00	2026-05-21 00:57:11.766984+00
24	1	728	lift	\N	6	\N	done	\N	23	2026-05-21 00:24:21.789905+00	2026-05-21 00:24:41.789905+00	2026-05-21 00:57:11.766984+00
25	1	728	move	exit	7	\N	done	\N	24	2026-05-21 00:24:41.789905+00	2026-05-21 00:25:51.789905+00	2026-05-21 00:57:11.766984+00
26	1	728	lower	\N	8	\N	done	\N	25	2026-05-21 00:25:51.789905+00	2026-05-21 00:26:11.789905+00	2026-05-21 00:57:11.766984+00
27	1	728	move	standby	9	\N	done	\N	26	2026-05-21 00:26:11.789905+00	2026-05-21 00:27:11.789905+00	2026-05-21 00:57:11.766984+00
28	1	757	move	entry	1	\N	done	\N	27	2026-05-20 20:01:54+00	2026-05-20 20:02:54+00	2026-05-21 00:57:11.766984+00
29	1	757	lift	\N	2	\N	done	\N	28	2026-05-20 20:02:54+00	2026-05-20 20:03:14+00	2026-05-21 00:57:11.766984+00
30	1	757	move	slot	3	\N	done	\N	29	2026-05-20 20:03:14+00	2026-05-20 20:04:44+00	2026-05-21 00:57:11.766984+00
31	1	757	lower	\N	4	\N	done	\N	30	2026-05-20 20:04:44+00	2026-05-20 20:05:04+00	2026-05-21 00:57:11.766984+00
32	2	757	move	slot	5	\N	done	\N	31	2026-05-21 00:19:01.789905+00	2026-05-21 00:20:21.789905+00	2026-05-21 00:57:11.766984+00
33	2	757	lift	\N	6	\N	done	\N	32	2026-05-21 00:20:21.789905+00	2026-05-21 00:20:41.789905+00	2026-05-21 00:57:11.766984+00
34	2	757	move	exit	7	\N	done	\N	33	2026-05-21 00:20:41.789905+00	2026-05-21 00:21:51.789905+00	2026-05-21 00:57:11.766984+00
35	2	757	lower	\N	8	\N	done	\N	34	2026-05-21 00:21:51.789905+00	2026-05-21 00:22:11.789905+00	2026-05-21 00:57:11.766984+00
36	2	757	move	standby	9	\N	done	\N	35	2026-05-21 00:22:11.789905+00	2026-05-21 00:23:11.789905+00	2026-05-21 00:57:11.766984+00
37	2	755	move	entry	1	\N	done	\N	36	2026-05-20 19:14:09+00	2026-05-20 19:15:09+00	2026-05-21 00:57:11.766984+00
38	2	755	lift	\N	2	\N	done	\N	37	2026-05-20 19:15:09+00	2026-05-20 19:15:29+00	2026-05-21 00:57:11.766984+00
39	2	755	move	slot	3	\N	done	\N	38	2026-05-20 19:15:29+00	2026-05-20 19:16:59+00	2026-05-21 00:57:11.766984+00
40	2	755	lower	\N	4	\N	done	\N	39	2026-05-20 19:16:59+00	2026-05-20 19:17:19+00	2026-05-21 00:57:11.766984+00
41	1	755	move	slot	5	\N	done	\N	40	2026-05-21 00:02:01.789905+00	2026-05-21 00:03:21.789905+00	2026-05-21 00:57:11.766984+00
42	1	755	lift	\N	6	\N	done	\N	41	2026-05-21 00:03:21.789905+00	2026-05-21 00:03:41.789905+00	2026-05-21 00:57:11.766984+00
43	1	755	move	exit	7	\N	done	\N	42	2026-05-21 00:03:41.789905+00	2026-05-21 00:04:51.789905+00	2026-05-21 00:57:11.766984+00
44	1	755	lower	\N	8	\N	done	\N	43	2026-05-21 00:04:51.789905+00	2026-05-21 00:05:11.789905+00	2026-05-21 00:57:11.766984+00
45	1	755	move	standby	9	\N	done	\N	44	2026-05-21 00:05:11.789905+00	2026-05-21 00:06:11.789905+00	2026-05-21 00:57:11.766984+00
46	1	754	move	entry	1	\N	done	\N	45	2026-05-20 20:17:28+00	2026-05-20 20:18:28+00	2026-05-21 00:57:11.766984+00
47	1	754	lift	\N	2	\N	done	\N	46	2026-05-20 20:18:28+00	2026-05-20 20:18:48+00	2026-05-21 00:57:11.766984+00
48	1	754	move	slot	3	\N	done	\N	47	2026-05-20 20:18:48+00	2026-05-20 20:20:18+00	2026-05-21 00:57:11.766984+00
49	1	754	lower	\N	4	\N	done	\N	48	2026-05-20 20:20:18+00	2026-05-20 20:20:38+00	2026-05-21 00:57:11.766984+00
50	2	754	move	slot	5	\N	done	\N	49	2026-05-21 00:01:01.789905+00	2026-05-21 00:02:21.789905+00	2026-05-21 00:57:11.766984+00
51	2	754	lift	\N	6	\N	done	\N	50	2026-05-21 00:02:21.789905+00	2026-05-21 00:02:41.789905+00	2026-05-21 00:57:11.766984+00
52	2	754	move	exit	7	\N	done	\N	51	2026-05-21 00:02:41.789905+00	2026-05-21 00:03:51.789905+00	2026-05-21 00:57:11.766984+00
53	2	754	lower	\N	8	\N	done	\N	52	2026-05-21 00:03:51.789905+00	2026-05-21 00:04:11.789905+00	2026-05-21 00:57:11.766984+00
54	2	754	move	standby	9	\N	done	\N	53	2026-05-21 00:04:11.789905+00	2026-05-21 00:05:11.789905+00	2026-05-21 00:57:11.766984+00
55	1	742	move	entry	1	\N	done	\N	54	2026-05-20 19:35:00+00	2026-05-20 19:36:00+00	2026-05-21 00:57:11.766984+00
56	1	742	lift	\N	2	\N	done	\N	55	2026-05-20 19:36:00+00	2026-05-20 19:36:20+00	2026-05-21 00:57:11.766984+00
57	1	742	move	slot	3	\N	done	\N	56	2026-05-20 19:36:20+00	2026-05-20 19:37:50+00	2026-05-21 00:57:11.766984+00
58	1	742	lower	\N	4	\N	done	\N	57	2026-05-20 19:37:50+00	2026-05-20 19:38:10+00	2026-05-21 00:57:11.766984+00
59	1	742	move	slot	5	\N	done	\N	58	2026-05-20 23:59:01.789905+00	2026-05-21 00:00:21.789905+00	2026-05-21 00:57:11.766984+00
60	1	742	lift	\N	6	\N	done	\N	59	2026-05-21 00:00:21.789905+00	2026-05-21 00:00:41.789905+00	2026-05-21 00:57:11.766984+00
61	1	742	move	exit	7	\N	done	\N	60	2026-05-21 00:00:41.789905+00	2026-05-21 00:01:51.789905+00	2026-05-21 00:57:11.766984+00
62	1	742	lower	\N	8	\N	done	\N	61	2026-05-21 00:01:51.789905+00	2026-05-21 00:02:11.789905+00	2026-05-21 00:57:11.766984+00
63	1	742	move	standby	9	\N	done	\N	62	2026-05-21 00:02:11.789905+00	2026-05-21 00:03:11.789905+00	2026-05-21 00:57:11.766984+00
64	2	729	move	entry	1	\N	done	\N	63	2026-05-20 16:21:08+00	2026-05-20 16:22:08+00	2026-05-21 00:57:11.766984+00
65	2	729	lift	\N	2	\N	done	\N	64	2026-05-20 16:22:08+00	2026-05-20 16:22:28+00	2026-05-21 00:57:11.766984+00
66	2	729	move	slot	3	\N	done	\N	65	2026-05-20 16:22:28+00	2026-05-20 16:23:58+00	2026-05-21 00:57:11.766984+00
67	2	729	lower	\N	4	\N	done	\N	66	2026-05-20 16:23:58+00	2026-05-20 16:24:18+00	2026-05-21 00:57:11.766984+00
68	1	729	move	slot	5	\N	done	\N	67	2026-05-20 23:46:58+00	2026-05-20 23:48:18+00	2026-05-21 00:57:11.766984+00
69	1	729	lift	\N	6	\N	done	\N	68	2026-05-20 23:48:18+00	2026-05-20 23:48:38+00	2026-05-21 00:57:11.766984+00
70	1	729	move	exit	7	\N	done	\N	69	2026-05-20 23:48:38+00	2026-05-20 23:49:48+00	2026-05-21 00:57:11.766984+00
71	1	729	lower	\N	8	\N	done	\N	70	2026-05-20 23:49:48+00	2026-05-20 23:50:08+00	2026-05-21 00:57:11.766984+00
72	1	729	move	standby	9	\N	done	\N	71	2026-05-20 23:50:08+00	2026-05-20 23:51:08+00	2026-05-21 00:57:11.766984+00
73	2	758	move	entry	1	\N	done	\N	72	2026-05-20 20:37:05+00	2026-05-20 20:38:05+00	2026-05-21 00:57:11.766984+00
74	2	758	lift	\N	2	\N	done	\N	73	2026-05-20 20:38:05+00	2026-05-20 20:38:25+00	2026-05-21 00:57:11.766984+00
75	2	758	move	slot	3	\N	done	\N	74	2026-05-20 20:38:25+00	2026-05-20 20:39:55+00	2026-05-21 00:57:11.766984+00
76	2	758	lower	\N	4	\N	done	\N	75	2026-05-20 20:39:55+00	2026-05-20 20:40:15+00	2026-05-21 00:57:11.766984+00
77	2	758	move	slot	5	\N	done	\N	76	2026-05-20 23:17:55+00	2026-05-20 23:19:15+00	2026-05-21 00:57:11.766984+00
78	2	758	lift	\N	6	\N	done	\N	77	2026-05-20 23:19:15+00	2026-05-20 23:19:35+00	2026-05-21 00:57:11.766984+00
79	2	758	move	exit	7	\N	done	\N	78	2026-05-20 23:19:35+00	2026-05-20 23:20:45+00	2026-05-21 00:57:11.766984+00
80	2	758	lower	\N	8	\N	done	\N	79	2026-05-20 23:20:45+00	2026-05-20 23:21:05+00	2026-05-21 00:57:11.766984+00
81	2	758	move	standby	9	\N	done	\N	80	2026-05-20 23:21:05+00	2026-05-20 23:22:05+00	2026-05-21 00:57:11.766984+00
82	2	733	move	entry	1	\N	done	\N	81	2026-05-20 15:35:16+00	2026-05-20 15:36:16+00	2026-05-21 00:57:11.766984+00
83	2	733	lift	\N	2	\N	done	\N	82	2026-05-20 15:36:16+00	2026-05-20 15:36:36+00	2026-05-21 00:57:11.766984+00
84	2	733	move	slot	3	\N	done	\N	83	2026-05-20 15:36:36+00	2026-05-20 15:38:06+00	2026-05-21 00:57:11.766984+00
85	2	733	lower	\N	4	\N	done	\N	84	2026-05-20 15:38:06+00	2026-05-20 15:38:26+00	2026-05-21 00:57:11.766984+00
86	2	733	move	slot	5	\N	done	\N	85	2026-05-20 22:54:06+00	2026-05-20 22:55:26+00	2026-05-21 00:57:11.766984+00
87	2	733	lift	\N	6	\N	done	\N	86	2026-05-20 22:55:26+00	2026-05-20 22:55:46+00	2026-05-21 00:57:11.766984+00
88	2	733	move	exit	7	\N	done	\N	87	2026-05-20 22:55:46+00	2026-05-20 22:56:56+00	2026-05-21 00:57:11.766984+00
89	2	733	lower	\N	8	\N	done	\N	88	2026-05-20 22:56:56+00	2026-05-20 22:57:16+00	2026-05-21 00:57:11.766984+00
90	2	733	move	standby	9	\N	done	\N	89	2026-05-20 22:57:16+00	2026-05-20 22:58:16+00	2026-05-21 00:57:11.766984+00
91	2	756	move	entry	1	\N	done	\N	90	2026-05-20 17:41:58+00	2026-05-20 17:42:58+00	2026-05-21 00:57:11.766984+00
92	2	756	lift	\N	2	\N	done	\N	91	2026-05-20 17:42:58+00	2026-05-20 17:43:18+00	2026-05-21 00:57:11.766984+00
93	2	756	move	slot	3	\N	done	\N	92	2026-05-20 17:43:18+00	2026-05-20 17:44:48+00	2026-05-21 00:57:11.766984+00
94	2	756	lower	\N	4	\N	done	\N	93	2026-05-20 17:44:48+00	2026-05-20 17:45:08+00	2026-05-21 00:57:11.766984+00
95	2	756	move	slot	5	\N	done	\N	94	2026-05-20 22:41:48+00	2026-05-20 22:43:08+00	2026-05-21 00:57:11.766984+00
96	2	756	lift	\N	6	\N	done	\N	95	2026-05-20 22:43:08+00	2026-05-20 22:43:28+00	2026-05-21 00:57:11.766984+00
97	2	756	move	exit	7	\N	done	\N	96	2026-05-20 22:43:28+00	2026-05-20 22:44:38+00	2026-05-21 00:57:11.766984+00
98	2	756	lower	\N	8	\N	done	\N	97	2026-05-20 22:44:38+00	2026-05-20 22:44:58+00	2026-05-21 00:57:11.766984+00
99	2	756	move	standby	9	\N	done	\N	98	2026-05-20 22:44:58+00	2026-05-20 22:45:58+00	2026-05-21 00:57:11.766984+00
100	2	741	move	entry	1	\N	done	\N	99	2026-05-20 18:02:01+00	2026-05-20 18:03:01+00	2026-05-21 00:57:11.766984+00
101	2	741	lift	\N	2	\N	done	\N	100	2026-05-20 18:03:01+00	2026-05-20 18:03:21+00	2026-05-21 00:57:11.766984+00
102	2	741	move	slot	3	\N	done	\N	101	2026-05-20 18:03:21+00	2026-05-20 18:04:51+00	2026-05-21 00:57:11.766984+00
103	2	741	lower	\N	4	\N	done	\N	102	2026-05-20 18:04:51+00	2026-05-20 18:05:11+00	2026-05-21 00:57:11.766984+00
104	2	741	move	slot	5	\N	done	\N	103	2026-05-20 21:27:51+00	2026-05-20 21:29:11+00	2026-05-21 00:57:11.766984+00
105	2	741	lift	\N	6	\N	done	\N	104	2026-05-20 21:29:11+00	2026-05-20 21:29:31+00	2026-05-21 00:57:11.766984+00
106	2	741	move	exit	7	\N	done	\N	105	2026-05-20 21:29:31+00	2026-05-20 21:30:41+00	2026-05-21 00:57:11.766984+00
107	2	741	lower	\N	8	\N	done	\N	106	2026-05-20 21:30:41+00	2026-05-20 21:31:01+00	2026-05-21 00:57:11.766984+00
108	2	741	move	standby	9	\N	done	\N	107	2026-05-20 21:31:01+00	2026-05-20 21:32:01+00	2026-05-21 00:57:11.766984+00
109	2	752	move	entry	1	\N	done	\N	108	2026-05-20 17:24:01+00	2026-05-20 17:25:01+00	2026-05-21 00:57:11.766984+00
110	2	752	lift	\N	2	\N	done	\N	109	2026-05-20 17:25:01+00	2026-05-20 17:25:21+00	2026-05-21 00:57:11.766984+00
111	2	752	move	slot	3	\N	done	\N	110	2026-05-20 17:25:21+00	2026-05-20 17:26:51+00	2026-05-21 00:57:11.766984+00
112	2	752	lower	\N	4	\N	done	\N	111	2026-05-20 17:26:51+00	2026-05-20 17:27:11+00	2026-05-21 00:57:11.766984+00
113	2	752	move	slot	5	\N	done	\N	112	2026-05-20 21:10:51+00	2026-05-20 21:12:11+00	2026-05-21 00:57:11.766984+00
114	2	752	lift	\N	6	\N	done	\N	113	2026-05-20 21:12:11+00	2026-05-20 21:12:31+00	2026-05-21 00:57:11.766984+00
115	2	752	move	exit	7	\N	done	\N	114	2026-05-20 21:12:31+00	2026-05-20 21:13:41+00	2026-05-21 00:57:11.766984+00
116	2	752	lower	\N	8	\N	done	\N	115	2026-05-20 21:13:41+00	2026-05-20 21:14:01+00	2026-05-21 00:57:11.766984+00
117	2	752	move	standby	9	\N	done	\N	116	2026-05-20 21:14:01+00	2026-05-20 21:15:01+00	2026-05-21 00:57:11.766984+00
118	2	732	move	entry	1	\N	done	\N	117	2026-05-20 19:43:21+00	2026-05-20 19:44:21+00	2026-05-21 00:57:11.766984+00
119	2	732	lift	\N	2	\N	done	\N	118	2026-05-20 19:44:21+00	2026-05-20 19:44:41+00	2026-05-21 00:57:11.766984+00
120	2	732	move	slot	3	\N	done	\N	119	2026-05-20 19:44:41+00	2026-05-20 19:46:11+00	2026-05-21 00:57:11.766984+00
121	2	732	lower	\N	4	\N	done	\N	120	2026-05-20 19:46:11+00	2026-05-20 19:46:31+00	2026-05-21 00:57:11.766984+00
122	2	732	move	slot	5	\N	done	\N	121	2026-05-20 21:08:11+00	2026-05-20 21:09:31+00	2026-05-21 00:57:11.766984+00
123	2	732	lift	\N	6	\N	done	\N	122	2026-05-20 21:09:31+00	2026-05-20 21:09:51+00	2026-05-21 00:57:11.766984+00
124	2	732	move	exit	7	\N	done	\N	123	2026-05-20 21:09:51+00	2026-05-20 21:11:01+00	2026-05-21 00:57:11.766984+00
125	2	732	lower	\N	8	\N	done	\N	124	2026-05-20 21:11:01+00	2026-05-20 21:11:21+00	2026-05-21 00:57:11.766984+00
126	2	732	move	standby	9	\N	done	\N	125	2026-05-20 21:11:21+00	2026-05-20 21:12:21+00	2026-05-21 00:57:11.766984+00
127	2	749	move	entry	1	\N	done	\N	126	2026-05-20 18:48:35+00	2026-05-20 18:49:35+00	2026-05-21 00:57:11.766984+00
128	2	749	lift	\N	2	\N	done	\N	127	2026-05-20 18:49:35+00	2026-05-20 18:49:55+00	2026-05-21 00:57:11.766984+00
129	2	749	move	slot	3	\N	done	\N	128	2026-05-20 18:49:55+00	2026-05-20 18:51:25+00	2026-05-21 00:57:11.766984+00
130	2	749	lower	\N	4	\N	done	\N	129	2026-05-20 18:51:25+00	2026-05-20 18:51:45+00	2026-05-21 00:57:11.766984+00
131	1	749	move	slot	5	\N	done	\N	130	2026-05-20 20:16:25+00	2026-05-20 20:17:45+00	2026-05-21 00:57:11.766984+00
132	1	749	lift	\N	6	\N	done	\N	131	2026-05-20 20:17:45+00	2026-05-20 20:18:05+00	2026-05-21 00:57:11.766984+00
133	1	749	move	exit	7	\N	done	\N	132	2026-05-20 20:18:05+00	2026-05-20 20:19:15+00	2026-05-21 00:57:11.766984+00
134	1	749	lower	\N	8	\N	done	\N	133	2026-05-20 20:19:15+00	2026-05-20 20:19:35+00	2026-05-21 00:57:11.766984+00
135	1	749	move	standby	9	\N	done	\N	134	2026-05-20 20:19:35+00	2026-05-20 20:20:35+00	2026-05-21 00:57:11.766984+00
136	1	744	move	entry	1	\N	done	\N	135	2026-05-20 14:40:07+00	2026-05-20 14:41:07+00	2026-05-21 00:57:11.766984+00
137	1	744	lift	\N	2	\N	done	\N	136	2026-05-20 14:41:07+00	2026-05-20 14:41:27+00	2026-05-21 00:57:11.766984+00
138	1	744	move	slot	3	\N	done	\N	137	2026-05-20 14:41:27+00	2026-05-20 14:42:57+00	2026-05-21 00:57:11.766984+00
139	1	744	lower	\N	4	\N	done	\N	138	2026-05-20 14:42:57+00	2026-05-20 14:43:17+00	2026-05-21 00:57:11.766984+00
140	2	744	move	slot	5	\N	done	\N	139	2026-05-20 20:11:57+00	2026-05-20 20:13:17+00	2026-05-21 00:57:11.766984+00
141	2	744	lift	\N	6	\N	done	\N	140	2026-05-20 20:13:17+00	2026-05-20 20:13:37+00	2026-05-21 00:57:11.766984+00
142	2	744	move	exit	7	\N	done	\N	141	2026-05-20 20:13:37+00	2026-05-20 20:14:47+00	2026-05-21 00:57:11.766984+00
143	2	744	lower	\N	8	\N	done	\N	142	2026-05-20 20:14:47+00	2026-05-20 20:15:07+00	2026-05-21 00:57:11.766984+00
144	2	744	move	standby	9	\N	done	\N	143	2026-05-20 20:15:07+00	2026-05-20 20:16:07+00	2026-05-21 00:57:11.766984+00
145	2	743	move	entry	1	\N	done	\N	144	2026-05-20 17:25:52+00	2026-05-20 17:26:52+00	2026-05-21 00:57:11.766984+00
146	2	743	lift	\N	2	\N	done	\N	145	2026-05-20 17:26:52+00	2026-05-20 17:27:12+00	2026-05-21 00:57:11.766984+00
147	2	743	move	slot	3	\N	done	\N	146	2026-05-20 17:27:12+00	2026-05-20 17:28:42+00	2026-05-21 00:57:11.766984+00
148	2	743	lower	\N	4	\N	done	\N	147	2026-05-20 17:28:42+00	2026-05-20 17:29:02+00	2026-05-21 00:57:11.766984+00
149	2	743	move	slot	5	\N	done	\N	148	2026-05-20 20:11:42+00	2026-05-20 20:13:02+00	2026-05-21 00:57:11.766984+00
150	2	743	lift	\N	6	\N	done	\N	149	2026-05-20 20:13:02+00	2026-05-20 20:13:22+00	2026-05-21 00:57:11.766984+00
151	2	743	move	exit	7	\N	done	\N	150	2026-05-20 20:13:22+00	2026-05-20 20:14:32+00	2026-05-21 00:57:11.766984+00
152	2	743	lower	\N	8	\N	done	\N	151	2026-05-20 20:14:32+00	2026-05-20 20:14:52+00	2026-05-21 00:57:11.766984+00
153	2	743	move	standby	9	\N	done	\N	152	2026-05-20 20:14:52+00	2026-05-20 20:15:52+00	2026-05-21 00:57:11.766984+00
154	2	745	move	entry	1	\N	done	\N	153	2026-05-20 19:01:29+00	2026-05-20 19:02:29+00	2026-05-21 00:57:11.766984+00
155	2	745	lift	\N	2	\N	done	\N	154	2026-05-20 19:02:29+00	2026-05-20 19:02:49+00	2026-05-21 00:57:11.766984+00
156	2	745	move	slot	3	\N	done	\N	155	2026-05-20 19:02:49+00	2026-05-20 19:04:19+00	2026-05-21 00:57:11.766984+00
157	2	745	lower	\N	4	\N	done	\N	156	2026-05-20 19:04:19+00	2026-05-20 19:04:39+00	2026-05-21 00:57:11.766984+00
158	1	745	move	slot	5	\N	done	\N	157	2026-05-20 20:11:19+00	2026-05-20 20:12:39+00	2026-05-21 00:57:11.766984+00
159	1	745	lift	\N	6	\N	done	\N	158	2026-05-20 20:12:39+00	2026-05-20 20:12:59+00	2026-05-21 00:57:11.766984+00
160	1	745	move	exit	7	\N	done	\N	159	2026-05-20 20:12:59+00	2026-05-20 20:14:09+00	2026-05-21 00:57:11.766984+00
161	1	745	lower	\N	8	\N	done	\N	160	2026-05-20 20:14:09+00	2026-05-20 20:14:29+00	2026-05-21 00:57:11.766984+00
162	1	745	move	standby	9	\N	done	\N	161	2026-05-20 20:14:29+00	2026-05-20 20:15:29+00	2026-05-21 00:57:11.766984+00
163	2	747	move	entry	1	\N	done	\N	162	2026-05-20 16:55:11+00	2026-05-20 16:56:11+00	2026-05-21 00:57:11.766984+00
164	2	747	lift	\N	2	\N	done	\N	163	2026-05-20 16:56:11+00	2026-05-20 16:56:31+00	2026-05-21 00:57:11.766984+00
165	2	747	move	slot	3	\N	done	\N	164	2026-05-20 16:56:31+00	2026-05-20 16:58:01+00	2026-05-21 00:57:11.766984+00
166	2	747	lower	\N	4	\N	done	\N	165	2026-05-20 16:58:01+00	2026-05-20 16:58:21+00	2026-05-21 00:57:11.766984+00
167	2	747	move	slot	5	\N	done	\N	166	2026-05-20 20:09:01+00	2026-05-20 20:10:21+00	2026-05-21 00:57:11.766984+00
168	2	747	lift	\N	6	\N	done	\N	167	2026-05-20 20:10:21+00	2026-05-20 20:10:41+00	2026-05-21 00:57:11.766984+00
169	2	747	move	exit	7	\N	done	\N	168	2026-05-20 20:10:41+00	2026-05-20 20:11:51+00	2026-05-21 00:57:11.766984+00
170	2	747	lower	\N	8	\N	done	\N	169	2026-05-20 20:11:51+00	2026-05-20 20:12:11+00	2026-05-21 00:57:11.766984+00
171	2	747	move	standby	9	\N	done	\N	170	2026-05-20 20:12:11+00	2026-05-20 20:13:11+00	2026-05-21 00:57:11.766984+00
172	2	735	move	entry	1	\N	done	\N	171	2026-05-20 14:30:39+00	2026-05-20 14:31:39+00	2026-05-21 00:57:11.766984+00
173	2	735	lift	\N	2	\N	done	\N	172	2026-05-20 14:31:39+00	2026-05-20 14:31:59+00	2026-05-21 00:57:11.766984+00
174	2	735	move	slot	3	\N	done	\N	173	2026-05-20 14:31:59+00	2026-05-20 14:33:29+00	2026-05-21 00:57:11.766984+00
175	2	735	lower	\N	4	\N	done	\N	174	2026-05-20 14:33:29+00	2026-05-20 14:33:49+00	2026-05-21 00:57:11.766984+00
176	2	735	move	slot	5	\N	done	\N	175	2026-05-20 17:42:29+00	2026-05-20 17:43:49+00	2026-05-21 00:57:11.766984+00
177	2	735	lift	\N	6	\N	done	\N	176	2026-05-20 17:43:49+00	2026-05-20 17:44:09+00	2026-05-21 00:57:11.766984+00
178	2	735	move	exit	7	\N	done	\N	177	2026-05-20 17:44:09+00	2026-05-20 17:45:19+00	2026-05-21 00:57:11.766984+00
179	2	735	lower	\N	8	\N	done	\N	178	2026-05-20 17:45:19+00	2026-05-20 17:45:39+00	2026-05-21 00:57:11.766984+00
180	2	735	move	standby	9	\N	done	\N	179	2026-05-20 17:45:39+00	2026-05-20 17:46:39+00	2026-05-21 00:57:11.766984+00
181	2	750	move	entry	1	\N	done	\N	180	2026-05-20 11:31:47+00	2026-05-20 11:32:47+00	2026-05-21 00:57:11.766984+00
182	2	750	lift	\N	2	\N	done	\N	181	2026-05-20 11:32:47+00	2026-05-20 11:33:07+00	2026-05-21 00:57:11.766984+00
183	2	750	move	slot	3	\N	done	\N	182	2026-05-20 11:33:07+00	2026-05-20 11:34:37+00	2026-05-21 00:57:11.766984+00
184	2	750	lower	\N	4	\N	done	\N	183	2026-05-20 11:34:37+00	2026-05-20 11:34:57+00	2026-05-21 00:57:11.766984+00
185	1	750	move	slot	5	\N	done	\N	184	2026-05-20 17:20:37+00	2026-05-20 17:21:57+00	2026-05-21 00:57:11.766984+00
186	1	750	lift	\N	6	\N	done	\N	185	2026-05-20 17:21:57+00	2026-05-20 17:22:17+00	2026-05-21 00:57:11.766984+00
187	1	750	move	exit	7	\N	done	\N	186	2026-05-20 17:22:17+00	2026-05-20 17:23:27+00	2026-05-21 00:57:11.766984+00
188	1	750	lower	\N	8	\N	done	\N	187	2026-05-20 17:23:27+00	2026-05-20 17:23:47+00	2026-05-21 00:57:11.766984+00
189	1	750	move	standby	9	\N	done	\N	188	2026-05-20 17:23:47+00	2026-05-20 17:24:47+00	2026-05-21 00:57:11.766984+00
190	2	748	move	entry	1	\N	done	\N	189	2026-05-20 13:18:09+00	2026-05-20 13:19:09+00	2026-05-21 00:57:11.766984+00
191	2	748	lift	\N	2	\N	done	\N	190	2026-05-20 13:19:09+00	2026-05-20 13:19:29+00	2026-05-21 00:57:11.766984+00
192	2	748	move	slot	3	\N	done	\N	191	2026-05-20 13:19:29+00	2026-05-20 13:20:59+00	2026-05-21 00:57:11.766984+00
193	2	748	lower	\N	4	\N	done	\N	192	2026-05-20 13:20:59+00	2026-05-20 13:21:19+00	2026-05-21 00:57:11.766984+00
194	1	748	move	slot	5	\N	done	\N	193	2026-05-20 16:35:59+00	2026-05-20 16:37:19+00	2026-05-21 00:57:11.766984+00
195	1	748	lift	\N	6	\N	done	\N	194	2026-05-20 16:37:19+00	2026-05-20 16:37:39+00	2026-05-21 00:57:11.766984+00
196	1	748	move	exit	7	\N	done	\N	195	2026-05-20 16:37:39+00	2026-05-20 16:38:49+00	2026-05-21 00:57:11.766984+00
197	1	748	lower	\N	8	\N	done	\N	196	2026-05-20 16:38:49+00	2026-05-20 16:39:09+00	2026-05-21 00:57:11.766984+00
198	1	748	move	standby	9	\N	done	\N	197	2026-05-20 16:39:09+00	2026-05-20 16:40:09+00	2026-05-21 00:57:11.766984+00
199	2	753	move	entry	1	\N	done	\N	198	2026-05-20 10:27:43+00	2026-05-20 10:28:43+00	2026-05-21 00:57:11.766984+00
200	2	753	lift	\N	2	\N	done	\N	199	2026-05-20 10:28:43+00	2026-05-20 10:29:03+00	2026-05-21 00:57:11.766984+00
201	2	753	move	slot	3	\N	done	\N	200	2026-05-20 10:29:03+00	2026-05-20 10:30:33+00	2026-05-21 00:57:11.766984+00
202	2	753	lower	\N	4	\N	done	\N	201	2026-05-20 10:30:33+00	2026-05-20 10:30:53+00	2026-05-21 00:57:11.766984+00
203	2	753	move	slot	5	\N	done	\N	202	2026-05-20 15:58:33+00	2026-05-20 15:59:53+00	2026-05-21 00:57:11.766984+00
204	2	753	lift	\N	6	\N	done	\N	203	2026-05-20 15:59:53+00	2026-05-20 16:00:13+00	2026-05-21 00:57:11.766984+00
205	2	753	move	exit	7	\N	done	\N	204	2026-05-20 16:00:13+00	2026-05-20 16:01:23+00	2026-05-21 00:57:11.766984+00
206	2	753	lower	\N	8	\N	done	\N	205	2026-05-20 16:01:23+00	2026-05-20 16:01:43+00	2026-05-21 00:57:11.766984+00
207	2	753	move	standby	9	\N	done	\N	206	2026-05-20 16:01:43+00	2026-05-20 16:02:43+00	2026-05-21 00:57:11.766984+00
208	2	740	move	entry	1	\N	done	\N	207	2026-05-20 07:41:56+00	2026-05-20 07:42:56+00	2026-05-21 00:57:11.766984+00
209	2	740	lift	\N	2	\N	done	\N	208	2026-05-20 07:42:56+00	2026-05-20 07:43:16+00	2026-05-21 00:57:11.766984+00
210	2	740	move	slot	3	\N	done	\N	209	2026-05-20 07:43:16+00	2026-05-20 07:44:46+00	2026-05-21 00:57:11.766984+00
211	2	740	lower	\N	4	\N	done	\N	210	2026-05-20 07:44:46+00	2026-05-20 07:45:06+00	2026-05-21 00:57:11.766984+00
212	2	740	move	slot	5	\N	done	\N	211	2026-05-20 15:14:46+00	2026-05-20 15:16:06+00	2026-05-21 00:57:11.766984+00
213	2	740	lift	\N	6	\N	done	\N	212	2026-05-20 15:16:06+00	2026-05-20 15:16:26+00	2026-05-21 00:57:11.766984+00
214	2	740	move	exit	7	\N	done	\N	213	2026-05-20 15:16:26+00	2026-05-20 15:17:36+00	2026-05-21 00:57:11.766984+00
215	2	740	lower	\N	8	\N	done	\N	214	2026-05-20 15:17:36+00	2026-05-20 15:17:56+00	2026-05-21 00:57:11.766984+00
216	2	740	move	standby	9	\N	done	\N	215	2026-05-20 15:17:56+00	2026-05-20 15:18:56+00	2026-05-21 00:57:11.766984+00
217	1	760	move	entry	1	\N	done	\N	216	2026-05-20 11:41:30+00	2026-05-20 11:42:30+00	2026-05-21 00:57:11.766984+00
218	1	760	lift	\N	2	\N	done	\N	217	2026-05-20 11:42:30+00	2026-05-20 11:42:50+00	2026-05-21 00:57:11.766984+00
219	1	760	move	slot	3	\N	done	\N	218	2026-05-20 11:42:50+00	2026-05-20 11:44:20+00	2026-05-21 00:57:11.766984+00
220	1	760	lower	\N	4	\N	done	\N	219	2026-05-20 11:44:20+00	2026-05-20 11:44:40+00	2026-05-21 00:57:11.766984+00
221	1	760	move	slot	5	\N	done	\N	220	2026-05-20 14:37:20+00	2026-05-20 14:38:40+00	2026-05-21 00:57:11.766984+00
222	1	760	lift	\N	6	\N	done	\N	221	2026-05-20 14:38:40+00	2026-05-20 14:39:00+00	2026-05-21 00:57:11.766984+00
223	1	760	move	exit	7	\N	done	\N	222	2026-05-20 14:39:00+00	2026-05-20 14:40:10+00	2026-05-21 00:57:11.766984+00
224	1	760	lower	\N	8	\N	done	\N	223	2026-05-20 14:40:10+00	2026-05-20 14:40:30+00	2026-05-21 00:57:11.766984+00
225	1	760	move	standby	9	\N	done	\N	224	2026-05-20 14:40:30+00	2026-05-20 14:41:30+00	2026-05-21 00:57:11.766984+00
226	1	746	move	entry	1	\N	done	\N	225	2026-05-20 08:53:14+00	2026-05-20 08:54:14+00	2026-05-21 00:57:11.766984+00
227	1	746	lift	\N	2	\N	done	\N	226	2026-05-20 08:54:14+00	2026-05-20 08:54:34+00	2026-05-21 00:57:11.766984+00
228	1	746	move	slot	3	\N	done	\N	227	2026-05-20 08:54:34+00	2026-05-20 08:56:04+00	2026-05-21 00:57:11.766984+00
229	1	746	lower	\N	4	\N	done	\N	228	2026-05-20 08:56:04+00	2026-05-20 08:56:24+00	2026-05-21 00:57:11.766984+00
230	2	746	move	slot	5	\N	done	\N	229	2026-05-20 14:09:04+00	2026-05-20 14:10:24+00	2026-05-21 00:57:11.766984+00
231	2	746	lift	\N	6	\N	done	\N	230	2026-05-20 14:10:24+00	2026-05-20 14:10:44+00	2026-05-21 00:57:11.766984+00
232	2	746	move	exit	7	\N	done	\N	231	2026-05-20 14:10:44+00	2026-05-20 14:11:54+00	2026-05-21 00:57:11.766984+00
233	2	746	lower	\N	8	\N	done	\N	232	2026-05-20 14:11:54+00	2026-05-20 14:12:14+00	2026-05-21 00:57:11.766984+00
234	2	746	move	standby	9	\N	done	\N	233	2026-05-20 14:12:14+00	2026-05-20 14:13:14+00	2026-05-21 00:57:11.766984+00
235	2	730	move	entry	1	\N	done	\N	234	2026-05-20 09:00:35+00	2026-05-20 09:01:35+00	2026-05-21 00:57:11.766984+00
236	2	730	lift	\N	2	\N	done	\N	235	2026-05-20 09:01:35+00	2026-05-20 09:01:55+00	2026-05-21 00:57:11.766984+00
237	2	730	move	slot	3	\N	done	\N	236	2026-05-20 09:01:55+00	2026-05-20 09:03:25+00	2026-05-21 00:57:11.766984+00
238	2	730	lower	\N	4	\N	done	\N	237	2026-05-20 09:03:25+00	2026-05-20 09:03:45+00	2026-05-21 00:57:11.766984+00
239	2	730	move	slot	5	\N	done	\N	238	2026-05-20 13:33:25+00	2026-05-20 13:34:45+00	2026-05-21 00:57:11.766984+00
240	2	730	lift	\N	6	\N	done	\N	239	2026-05-20 13:34:45+00	2026-05-20 13:35:05+00	2026-05-21 00:57:11.766984+00
241	2	730	move	exit	7	\N	done	\N	240	2026-05-20 13:35:05+00	2026-05-20 13:36:15+00	2026-05-21 00:57:11.766984+00
242	2	730	lower	\N	8	\N	done	\N	241	2026-05-20 13:36:15+00	2026-05-20 13:36:35+00	2026-05-21 00:57:11.766984+00
243	2	730	move	standby	9	\N	done	\N	242	2026-05-20 13:36:35+00	2026-05-20 13:37:35+00	2026-05-21 00:57:11.766984+00
244	1	734	move	entry	1	\N	done	\N	243	2026-05-20 09:18:31+00	2026-05-20 09:19:31+00	2026-05-21 00:57:11.766984+00
245	1	734	lift	\N	2	\N	done	\N	244	2026-05-20 09:19:31+00	2026-05-20 09:19:51+00	2026-05-21 00:57:11.766984+00
246	1	734	move	slot	3	\N	done	\N	245	2026-05-20 09:19:51+00	2026-05-20 09:21:21+00	2026-05-21 00:57:11.766984+00
247	1	734	lower	\N	4	\N	done	\N	246	2026-05-20 09:21:21+00	2026-05-20 09:21:41+00	2026-05-21 00:57:11.766984+00
248	2	734	move	slot	5	\N	done	\N	247	2026-05-20 13:07:21+00	2026-05-20 13:08:41+00	2026-05-21 00:57:11.766984+00
249	2	734	lift	\N	6	\N	done	\N	248	2026-05-20 13:08:41+00	2026-05-20 13:09:01+00	2026-05-21 00:57:11.766984+00
250	2	734	move	exit	7	\N	done	\N	249	2026-05-20 13:09:01+00	2026-05-20 13:10:11+00	2026-05-21 00:57:11.766984+00
251	2	734	lower	\N	8	\N	done	\N	250	2026-05-20 13:10:11+00	2026-05-20 13:10:31+00	2026-05-21 00:57:11.766984+00
252	2	734	move	standby	9	\N	done	\N	251	2026-05-20 13:10:31+00	2026-05-20 13:11:31+00	2026-05-21 00:57:11.766984+00
253	1	759	move	entry	1	\N	done	\N	252	2026-05-20 10:07:49+00	2026-05-20 10:08:49+00	2026-05-21 00:57:11.766984+00
254	1	759	lift	\N	2	\N	done	\N	253	2026-05-20 10:08:49+00	2026-05-20 10:09:09+00	2026-05-21 00:57:11.766984+00
255	1	759	move	slot	3	\N	done	\N	254	2026-05-20 10:09:09+00	2026-05-20 10:10:39+00	2026-05-21 00:57:11.766984+00
256	1	759	lower	\N	4	\N	done	\N	255	2026-05-20 10:10:39+00	2026-05-20 10:10:59+00	2026-05-21 00:57:11.766984+00
257	2	759	move	slot	5	\N	done	\N	256	2026-05-20 12:08:39+00	2026-05-20 12:09:59+00	2026-05-21 00:57:11.766984+00
258	2	759	lift	\N	6	\N	done	\N	257	2026-05-20 12:09:59+00	2026-05-20 12:10:19+00	2026-05-21 00:57:11.766984+00
259	2	759	move	exit	7	\N	done	\N	258	2026-05-20 12:10:19+00	2026-05-20 12:11:29+00	2026-05-21 00:57:11.766984+00
260	2	759	lower	\N	8	\N	done	\N	259	2026-05-20 12:11:29+00	2026-05-20 12:11:49+00	2026-05-21 00:57:11.766984+00
261	2	759	move	standby	9	\N	done	\N	260	2026-05-20 12:11:49+00	2026-05-20 12:12:49+00	2026-05-21 00:57:11.766984+00
262	2	731	move	entry	1	\N	done	\N	261	2026-05-20 10:32:29+00	2026-05-20 10:33:29+00	2026-05-21 00:57:11.766984+00
263	2	731	lift	\N	2	\N	done	\N	262	2026-05-20 10:33:29+00	2026-05-20 10:33:49+00	2026-05-21 00:57:11.766984+00
264	2	731	move	slot	3	\N	done	\N	263	2026-05-20 10:33:49+00	2026-05-20 10:35:19+00	2026-05-21 00:57:11.766984+00
265	2	731	lower	\N	4	\N	done	\N	264	2026-05-20 10:35:19+00	2026-05-20 10:35:39+00	2026-05-21 00:57:11.766984+00
266	2	731	move	slot	5	\N	done	\N	265	2026-05-20 12:07:19+00	2026-05-20 12:08:39+00	2026-05-21 00:57:11.766984+00
267	2	731	lift	\N	6	\N	done	\N	266	2026-05-20 12:08:39+00	2026-05-20 12:08:59+00	2026-05-21 00:57:11.766984+00
268	2	731	move	exit	7	\N	done	\N	267	2026-05-20 12:08:59+00	2026-05-20 12:10:09+00	2026-05-21 00:57:11.766984+00
269	2	731	lower	\N	8	\N	done	\N	268	2026-05-20 12:10:09+00	2026-05-20 12:10:29+00	2026-05-21 00:57:11.766984+00
270	2	731	move	standby	9	\N	done	\N	269	2026-05-20 12:10:29+00	2026-05-20 12:11:29+00	2026-05-21 00:57:11.766984+00
271	1	761	move	entry	1	\N	done	\N	270	2026-05-18 22:37:06+00	2026-05-18 22:38:06+00	2026-05-21 00:57:11.766984+00
272	1	761	lift	\N	2	\N	done	\N	271	2026-05-18 22:38:06+00	2026-05-18 22:38:26+00	2026-05-21 00:57:11.766984+00
273	1	761	move	slot	3	\N	done	\N	272	2026-05-18 22:38:26+00	2026-05-18 22:39:56+00	2026-05-21 00:57:11.766984+00
274	1	761	lower	\N	4	\N	done	\N	273	2026-05-18 22:39:56+00	2026-05-18 22:40:16+00	2026-05-21 00:57:11.766984+00
275	2	762	move	entry	1	\N	done	\N	274	2026-05-19 08:24:59+00	2026-05-19 08:25:59+00	2026-05-21 00:57:11.766984+00
276	2	762	lift	\N	2	\N	done	\N	275	2026-05-19 08:25:59+00	2026-05-19 08:26:19+00	2026-05-21 00:57:11.766984+00
277	2	762	move	slot	3	\N	done	\N	276	2026-05-19 08:26:19+00	2026-05-19 08:27:49+00	2026-05-21 00:57:11.766984+00
278	2	762	lower	\N	4	\N	done	\N	277	2026-05-19 08:27:49+00	2026-05-19 08:28:09+00	2026-05-21 00:57:11.766984+00
279	2	763	move	entry	1	\N	done	\N	278	2026-05-18 17:12:02+00	2026-05-18 17:13:02+00	2026-05-21 00:57:11.766984+00
280	2	763	lift	\N	2	\N	done	\N	279	2026-05-18 17:13:02+00	2026-05-18 17:13:22+00	2026-05-21 00:57:11.766984+00
281	2	763	move	slot	3	\N	done	\N	280	2026-05-18 17:13:22+00	2026-05-18 17:14:52+00	2026-05-21 00:57:11.766984+00
282	2	763	lower	\N	4	\N	done	\N	281	2026-05-18 17:14:52+00	2026-05-18 17:15:12+00	2026-05-21 00:57:11.766984+00
283	2	764	move	entry	1	\N	done	\N	282	2026-05-19 07:09:12+00	2026-05-19 07:10:12+00	2026-05-21 00:57:11.766984+00
284	2	764	lift	\N	2	\N	done	\N	283	2026-05-19 07:10:12+00	2026-05-19 07:10:32+00	2026-05-21 00:57:11.766984+00
285	2	764	move	slot	3	\N	done	\N	284	2026-05-19 07:10:32+00	2026-05-19 07:12:02+00	2026-05-21 00:57:11.766984+00
286	2	764	lower	\N	4	\N	done	\N	285	2026-05-19 07:12:02+00	2026-05-19 07:12:22+00	2026-05-21 00:57:11.766984+00
287	2	765	move	entry	1	\N	done	\N	286	2026-05-16 22:30:52+00	2026-05-16 22:31:52+00	2026-05-21 00:57:11.766984+00
288	2	765	lift	\N	2	\N	done	\N	287	2026-05-16 22:31:52+00	2026-05-16 22:32:12+00	2026-05-21 00:57:11.766984+00
289	2	765	move	slot	3	\N	done	\N	288	2026-05-16 22:32:12+00	2026-05-16 22:33:42+00	2026-05-21 00:57:11.766984+00
290	2	765	lower	\N	4	\N	done	\N	289	2026-05-16 22:33:42+00	2026-05-16 22:34:02+00	2026-05-21 00:57:11.766984+00
291	1	766	move	entry	1	\N	done	\N	290	2026-05-19 13:39:55+00	2026-05-19 13:40:55+00	2026-05-21 00:57:11.766984+00
292	1	766	lift	\N	2	\N	done	\N	291	2026-05-19 13:40:55+00	2026-05-19 13:41:15+00	2026-05-21 00:57:11.766984+00
293	1	766	move	slot	3	\N	done	\N	292	2026-05-19 13:41:15+00	2026-05-19 13:42:45+00	2026-05-21 00:57:11.766984+00
294	1	766	lower	\N	4	\N	done	\N	293	2026-05-19 13:42:45+00	2026-05-19 13:43:05+00	2026-05-21 00:57:11.766984+00
295	1	767	move	entry	1	\N	done	\N	294	2026-05-15 17:19:34+00	2026-05-15 17:20:34+00	2026-05-21 00:57:11.766984+00
296	1	767	lift	\N	2	\N	done	\N	295	2026-05-15 17:20:34+00	2026-05-15 17:20:54+00	2026-05-21 00:57:11.766984+00
297	1	767	move	slot	3	\N	done	\N	296	2026-05-15 17:20:54+00	2026-05-15 17:22:24+00	2026-05-21 00:57:11.766984+00
298	1	767	lower	\N	4	\N	done	\N	297	2026-05-15 17:22:24+00	2026-05-15 17:22:44+00	2026-05-21 00:57:11.766984+00
299	1	768	move	entry	1	\N	done	\N	298	2026-05-20 12:25:36+00	2026-05-20 12:26:36+00	2026-05-21 00:57:11.766984+00
300	1	768	lift	\N	2	\N	done	\N	299	2026-05-20 12:26:36+00	2026-05-20 12:26:56+00	2026-05-21 00:57:11.766984+00
301	1	768	move	slot	3	\N	done	\N	300	2026-05-20 12:26:56+00	2026-05-20 12:28:26+00	2026-05-21 00:57:11.766984+00
302	1	768	lower	\N	4	\N	done	\N	301	2026-05-20 12:28:26+00	2026-05-20 12:28:46+00	2026-05-21 00:57:11.766984+00
303	1	769	move	entry	1	\N	done	\N	302	2026-05-17 12:02:05+00	2026-05-17 12:03:05+00	2026-05-21 00:57:11.766984+00
304	1	769	lift	\N	2	\N	done	\N	303	2026-05-17 12:03:05+00	2026-05-17 12:03:25+00	2026-05-21 00:57:11.766984+00
305	1	769	move	slot	3	\N	done	\N	304	2026-05-17 12:03:25+00	2026-05-17 12:04:55+00	2026-05-21 00:57:11.766984+00
306	1	769	lower	\N	4	\N	done	\N	305	2026-05-17 12:04:55+00	2026-05-17 12:05:15+00	2026-05-21 00:57:11.766984+00
307	2	770	move	entry	1	\N	done	\N	306	2026-05-20 01:57:11.789905+00	2026-05-20 01:58:11.789905+00	2026-05-21 00:57:11.766984+00
308	2	770	lift	\N	2	\N	done	\N	307	2026-05-20 01:58:11.789905+00	2026-05-20 01:58:31.789905+00	2026-05-21 00:57:11.766984+00
309	2	770	move	slot	3	\N	done	\N	308	2026-05-20 01:58:31.789905+00	2026-05-20 02:00:01.789905+00	2026-05-21 00:57:11.766984+00
310	2	770	lower	\N	4	\N	done	\N	309	2026-05-20 02:00:01.789905+00	2026-05-20 02:00:21.789905+00	2026-05-21 00:57:11.766984+00
311	1	771	move	entry	1	\N	done	\N	310	2026-05-18 21:08:01+00	2026-05-18 21:09:01+00	2026-05-21 00:57:11.766984+00
312	1	771	lift	\N	2	\N	done	\N	311	2026-05-18 21:09:01+00	2026-05-18 21:09:21+00	2026-05-21 00:57:11.766984+00
313	1	771	move	slot	3	\N	done	\N	312	2026-05-18 21:09:21+00	2026-05-18 21:10:51+00	2026-05-21 00:57:11.766984+00
314	1	771	lower	\N	4	\N	done	\N	313	2026-05-18 21:10:51+00	2026-05-18 21:11:11+00	2026-05-21 00:57:11.766984+00
315	1	772	move	entry	1	\N	done	\N	314	2026-05-20 20:35:49+00	2026-05-20 20:36:49+00	2026-05-21 00:57:11.766984+00
316	1	772	lift	\N	2	\N	done	\N	315	2026-05-20 20:36:49+00	2026-05-20 20:37:09+00	2026-05-21 00:57:11.766984+00
317	1	772	move	slot	3	\N	done	\N	316	2026-05-20 20:37:09+00	2026-05-20 20:38:39+00	2026-05-21 00:57:11.766984+00
318	1	772	lower	\N	4	\N	done	\N	317	2026-05-20 20:38:39+00	2026-05-20 20:38:59+00	2026-05-21 00:57:11.766984+00
319	2	773	move	entry	1	\N	done	\N	318	2026-05-15 10:48:41+00	2026-05-15 10:49:41+00	2026-05-21 00:57:11.766984+00
320	2	773	lift	\N	2	\N	done	\N	319	2026-05-15 10:49:41+00	2026-05-15 10:50:01+00	2026-05-21 00:57:11.766984+00
321	2	773	move	slot	3	\N	done	\N	320	2026-05-15 10:50:01+00	2026-05-15 10:51:31+00	2026-05-21 00:57:11.766984+00
322	2	773	lower	\N	4	\N	done	\N	321	2026-05-15 10:51:31+00	2026-05-15 10:51:51+00	2026-05-21 00:57:11.766984+00
323	2	774	move	entry	1	\N	done	\N	322	2026-05-19 12:31:15+00	2026-05-19 12:32:15+00	2026-05-21 00:57:11.766984+00
324	2	774	lift	\N	2	\N	done	\N	323	2026-05-19 12:32:15+00	2026-05-19 12:32:35+00	2026-05-21 00:57:11.766984+00
325	2	774	move	slot	3	\N	done	\N	324	2026-05-19 12:32:35+00	2026-05-19 12:34:05+00	2026-05-21 00:57:11.766984+00
326	2	774	lower	\N	4	\N	done	\N	325	2026-05-19 12:34:05+00	2026-05-19 12:34:25+00	2026-05-21 00:57:11.766984+00
327	1	775	move	entry	1	\N	done	\N	326	2026-05-19 09:16:33+00	2026-05-19 09:17:33+00	2026-05-21 00:57:11.766984+00
328	1	775	lift	\N	2	\N	done	\N	327	2026-05-19 09:17:33+00	2026-05-19 09:17:53+00	2026-05-21 00:57:11.766984+00
329	1	775	move	slot	3	\N	done	\N	328	2026-05-19 09:17:53+00	2026-05-19 09:19:23+00	2026-05-21 00:57:11.766984+00
330	1	775	lower	\N	4	\N	done	\N	329	2026-05-19 09:19:23+00	2026-05-19 09:19:43+00	2026-05-21 00:57:11.766984+00
331	2	776	move	entry	1	\N	done	\N	330	2026-05-20 12:59:56+00	2026-05-20 13:00:56+00	2026-05-21 00:57:11.766984+00
332	2	776	lift	\N	2	\N	done	\N	331	2026-05-20 13:00:56+00	2026-05-20 13:01:16+00	2026-05-21 00:57:11.766984+00
333	2	776	move	slot	3	\N	done	\N	332	2026-05-20 13:01:16+00	2026-05-20 13:02:46+00	2026-05-21 00:57:11.766984+00
334	2	776	lower	\N	4	\N	done	\N	333	2026-05-20 13:02:46+00	2026-05-20 13:03:06+00	2026-05-21 00:57:11.766984+00
335	2	\N	move	standby	1	\N	cancelled	\N	334	2026-05-21 00:44:42.00401+00	2026-05-21 00:45:12.00401+00	2026-05-21 00:57:11.766984+00
\.


--
-- Name: bgw_job_id_seq; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.bgw_job_id_seq', 1001, true);


--
-- Name: chunk_column_stats_id_seq; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.chunk_column_stats_id_seq', 1, false);


--
-- Name: chunk_constraint_name; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.chunk_constraint_name', 15, true);


--
-- Name: chunk_id_seq; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.chunk_id_seq', 7, true);


--
-- Name: dimension_id_seq; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.dimension_id_seq', 2, true);


--
-- Name: dimension_slice_id_seq; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.dimension_slice_id_seq', 7, true);


--
-- Name: hypertable_id_seq; Type: SEQUENCE SET; Schema: _timescaledb_catalog; Owner: apro
--

SELECT pg_catalog.setval('_timescaledb_catalog.hypertable_id_seq', 2, true);


--
-- Name: apriltag_id_seq; Type: SEQUENCE SET; Schema: public; Owner: apro
--

SELECT pg_catalog.setval('public.apriltag_id_seq', 1, false);


--
-- Name: emergency_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: apro
--

SELECT pg_catalog.setval('public.emergency_log_id_seq', 15, true);


--
-- Name: parking_record_id_seq; Type: SEQUENCE SET; Schema: public; Owner: apro
--

SELECT pg_catalog.setval('public.parking_record_id_seq', 782, true);


--
-- Name: parking_slot_id_seq; Type: SEQUENCE SET; Schema: public; Owner: apro
--

SELECT pg_catalog.setval('public.parking_slot_id_seq', 28, true);


--
-- Name: robot_id_seq; Type: SEQUENCE SET; Schema: public; Owner: apro
--

SELECT pg_catalog.setval('public.robot_id_seq', 2, true);


--
-- Name: robot_task_id_seq; Type: SEQUENCE SET; Schema: public; Owner: apro
--

SELECT pg_catalog.setval('public.robot_task_id_seq', 335, true);


--
-- Name: _hyper_2_3_chunk 3_5_robot_status_log_pkey; Type: CONSTRAINT; Schema: _timescaledb_internal; Owner: apro
--

ALTER TABLE ONLY _timescaledb_internal._hyper_2_3_chunk
    ADD CONSTRAINT "3_5_robot_status_log_pkey" PRIMARY KEY ("time", robot_id);


--
-- Name: _hyper_1_7_chunk 7_14_robot_location_log_pkey; Type: CONSTRAINT; Schema: _timescaledb_internal; Owner: apro
--

ALTER TABLE ONLY _timescaledb_internal._hyper_1_7_chunk
    ADD CONSTRAINT "7_14_robot_location_log_pkey" PRIMARY KEY ("time", robot_id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: apriltag apriltag_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.apriltag
    ADD CONSTRAINT apriltag_pkey PRIMARY KEY (id);


--
-- Name: emergency_log emergency_log_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.emergency_log
    ADD CONSTRAINT emergency_log_pkey PRIMARY KEY (id);


--
-- Name: parking_record parking_record_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.parking_record
    ADD CONSTRAINT parking_record_pkey PRIMARY KEY (id);


--
-- Name: parking_slot parking_slot_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.parking_slot
    ADD CONSTRAINT parking_slot_pkey PRIMARY KEY (id);


--
-- Name: parking_slot parking_slot_slot_code_key; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.parking_slot
    ADD CONSTRAINT parking_slot_slot_code_key UNIQUE (slot_code);


--
-- Name: robot_location_log robot_location_log_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_location_log
    ADD CONSTRAINT robot_location_log_pkey PRIMARY KEY ("time", robot_id);


--
-- Name: robot robot_pair_id_key; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot
    ADD CONSTRAINT robot_pair_id_key UNIQUE (pair_id);


--
-- Name: robot robot_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot
    ADD CONSTRAINT robot_pkey PRIMARY KEY (id);


--
-- Name: robot robot_robot_code_key; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot
    ADD CONSTRAINT robot_robot_code_key UNIQUE (robot_code);


--
-- Name: robot_status_log robot_status_log_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_status_log
    ADD CONSTRAINT robot_status_log_pkey PRIMARY KEY ("time", robot_id);


--
-- Name: robot_task robot_task_pkey; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_task
    ADD CONSTRAINT robot_task_pkey PRIMARY KEY (id);


--
-- Name: robot_task uq_robot_task_record_seq; Type: CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_task
    ADD CONSTRAINT uq_robot_task_record_seq UNIQUE (record_id, seq);


--
-- Name: _hyper_1_7_chunk_ix_robot_location_log_robot_time; Type: INDEX; Schema: _timescaledb_internal; Owner: apro
--

CREATE INDEX _hyper_1_7_chunk_ix_robot_location_log_robot_time ON _timescaledb_internal._hyper_1_7_chunk USING btree (robot_id, "time");


--
-- Name: _hyper_1_7_chunk_robot_location_log_time_idx; Type: INDEX; Schema: _timescaledb_internal; Owner: apro
--

CREATE INDEX _hyper_1_7_chunk_robot_location_log_time_idx ON _timescaledb_internal._hyper_1_7_chunk USING btree ("time" DESC);


--
-- Name: _hyper_2_3_chunk_ix_robot_status_log_robot_time; Type: INDEX; Schema: _timescaledb_internal; Owner: apro
--

CREATE INDEX _hyper_2_3_chunk_ix_robot_status_log_robot_time ON _timescaledb_internal._hyper_2_3_chunk USING btree (robot_id, "time");


--
-- Name: _hyper_2_3_chunk_robot_status_log_time_idx; Type: INDEX; Schema: _timescaledb_internal; Owner: apro
--

CREATE INDEX _hyper_2_3_chunk_robot_status_log_time_idx ON _timescaledb_internal._hyper_2_3_chunk USING btree ("time" DESC);


--
-- Name: ix_robot_location_log_robot_time; Type: INDEX; Schema: public; Owner: apro
--

CREATE INDEX ix_robot_location_log_robot_time ON public.robot_location_log USING btree (robot_id, "time");


--
-- Name: ix_robot_status_log_robot_time; Type: INDEX; Schema: public; Owner: apro
--

CREATE INDEX ix_robot_status_log_robot_time ON public.robot_status_log USING btree (robot_id, "time");


--
-- Name: robot_location_log_time_idx; Type: INDEX; Schema: public; Owner: apro
--

CREATE INDEX robot_location_log_time_idx ON public.robot_location_log USING btree ("time" DESC);


--
-- Name: robot_status_log_time_idx; Type: INDEX; Schema: public; Owner: apro
--

CREATE INDEX robot_status_log_time_idx ON public.robot_status_log USING btree ("time" DESC);


--
-- Name: _hyper_2_3_chunk 3_6_robot_status_log_robot_id_fkey; Type: FK CONSTRAINT; Schema: _timescaledb_internal; Owner: apro
--

ALTER TABLE ONLY _timescaledb_internal._hyper_2_3_chunk
    ADD CONSTRAINT "3_6_robot_status_log_robot_id_fkey" FOREIGN KEY (robot_id) REFERENCES public.robot(id);


--
-- Name: _hyper_2_3_chunk 3_7_robot_status_log_task_id_fkey; Type: FK CONSTRAINT; Schema: _timescaledb_internal; Owner: apro
--

ALTER TABLE ONLY _timescaledb_internal._hyper_2_3_chunk
    ADD CONSTRAINT "3_7_robot_status_log_task_id_fkey" FOREIGN KEY (task_id) REFERENCES public.robot_task(id);


--
-- Name: _hyper_1_7_chunk 7_15_robot_location_log_robot_id_fkey; Type: FK CONSTRAINT; Schema: _timescaledb_internal; Owner: apro
--

ALTER TABLE ONLY _timescaledb_internal._hyper_1_7_chunk
    ADD CONSTRAINT "7_15_robot_location_log_robot_id_fkey" FOREIGN KEY (robot_id) REFERENCES public.robot(id);


--
-- Name: emergency_log emergency_log_robot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.emergency_log
    ADD CONSTRAINT emergency_log_robot_id_fkey FOREIGN KEY (robot_id) REFERENCES public.robot(id);


--
-- Name: emergency_log emergency_log_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.emergency_log
    ADD CONSTRAINT emergency_log_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.robot_task(id);


--
-- Name: parking_record parking_record_slot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.parking_record
    ADD CONSTRAINT parking_record_slot_id_fkey FOREIGN KEY (slot_id) REFERENCES public.parking_slot(id);


--
-- Name: robot robot_current_node_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot
    ADD CONSTRAINT robot_current_node_id_fkey FOREIGN KEY (current_node_id) REFERENCES public.apriltag(id);


--
-- Name: robot_location_log robot_location_log_robot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_location_log
    ADD CONSTRAINT robot_location_log_robot_id_fkey FOREIGN KEY (robot_id) REFERENCES public.robot(id);


--
-- Name: robot robot_pair_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot
    ADD CONSTRAINT robot_pair_id_fkey FOREIGN KEY (pair_id) REFERENCES public.robot(id);


--
-- Name: robot_status_log robot_status_log_robot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_status_log
    ADD CONSTRAINT robot_status_log_robot_id_fkey FOREIGN KEY (robot_id) REFERENCES public.robot(id);


--
-- Name: robot_status_log robot_status_log_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_status_log
    ADD CONSTRAINT robot_status_log_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.robot_task(id);


--
-- Name: robot_task robot_task_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_task
    ADD CONSTRAINT robot_task_record_id_fkey FOREIGN KEY (record_id) REFERENCES public.parking_record(id);


--
-- Name: robot_task robot_task_robot_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: apro
--

ALTER TABLE ONLY public.robot_task
    ADD CONSTRAINT robot_task_robot_id_fkey FOREIGN KEY (robot_id) REFERENCES public.robot(id);


--
-- PostgreSQL database dump complete
--

\unrestrict 5mIe6yoBrASBdIDckAHhz3ahb8F5joK3ww0xhIHS0nZbuasmI4qKRMY4gVlFCeV

