-- Canonical schema of the integrated drilling forecast contour.
-- Generated from integration/common/models.py by scripts/dump_schema.py.
-- PostgreSQL 16; compatible with SQLAlchemy create_all().

CREATE TABLE IF NOT EXISTS etl_runs (
	id SERIAL NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	rows_measurements INTEGER NOT NULL, 
	rows_lithology INTEGER NOT NULL, 
	rows_metrics INTEGER NOT NULL, 
	details JSON, 
	PRIMARY KEY (id)
);


CREATE TABLE IF NOT EXISTS model_metrics (
	id SERIAL NOT NULL, 
	model VARCHAR(64) NOT NULL, 
	target VARCHAR(4) NOT NULL, 
	scenario VARCHAR(32) NOT NULL, 
	split VARCHAR(16) NOT NULL, 
	r2 FLOAT, 
	mae FLOAT, 
	rmse FLOAT, 
	n INTEGER, 
	stage VARCHAR(32), 
	source VARCHAR(128) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_model_metric UNIQUE (model, target, scenario, split, source)
);


CREATE TABLE IF NOT EXISTS model_registry (
	model_id VARCHAR(64) NOT NULL, 
	display_name VARCHAR(64) NOT NULL, 
	task VARCHAR(16) NOT NULL, 
	architecture VARCHAR(32), 
	scenario VARCHAR(32), 
	artifact VARCHAR(256), 
	version VARCHAR(32) NOT NULL, 
	description TEXT, 
	extra JSON, 
	is_active BOOLEAN NOT NULL, 
	registered_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (model_id)
);


CREATE TABLE IF NOT EXISTS wells (
	well_id VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	field VARCHAR(64), 
	cluster VARCHAR(16), 
	customer VARCHAR(128), 
	depth_from_m FLOAT, 
	depth_to_m FLOAT, 
	source VARCHAR(128), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (well_id)
);


CREATE TABLE IF NOT EXISTS lithology_intervals (
	id SERIAL NOT NULL, 
	well_id VARCHAR(32) NOT NULL, 
	depth_from_m FLOAT NOT NULL, 
	depth_to_m FLOAT NOT NULL, 
	argillite_pct FLOAT, 
	siltstone_pct FLOAT, 
	sandstone_pct FLOAT, 
	dominant_rock VARCHAR(32), 
	description TEXT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_lithology_interval UNIQUE (well_id, depth_from_m, depth_to_m), 
	FOREIGN KEY(well_id) REFERENCES wells (well_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_lithology_intervals_well_id ON lithology_intervals (well_id);

CREATE TABLE IF NOT EXISTS measurements (
	well_id VARCHAR(32) NOT NULL, 
	depth_m FLOAT NOT NULL, 
	pressure_atm FLOAT NOT NULL, 
	torque_knm FLOAT NOT NULL, 
	rop_mh FLOAT, 
	dmk_min_m FLOAT, 
	mud_density_in_g_cm3 FLOAT, 
	mud_density_out_g_cm3 FLOAT, 
	temp_in_c FLOAT, 
	temp_out_c FLOAT, 
	methane_pct FLOAT, 
	ethane_pct FLOAT, 
	propane_pct FLOAT, 
	butane_pct FLOAT, 
	pentane_pct FLOAT, 
	sum_hc_pct FLOAT, 
	gas_total_pct FLOAT, 
	argillite_pct FLOAT, 
	siltstone_pct FLOAT, 
	sandstone_pct FLOAT, 
	dominant_rock VARCHAR(32), 
	quality_flag VARCHAR(32) NOT NULL, 
	source VARCHAR(128), 
	ingested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (well_id, depth_m), 
	FOREIGN KEY(well_id) REFERENCES wells (well_id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS predictions (
	id SERIAL NOT NULL, 
	well_id VARCHAR(32) NOT NULL, 
	depth_m FLOAT NOT NULL, 
	model_id VARCHAR(64) NOT NULL, 
	target VARCHAR(4) NOT NULL, 
	predicted_value FLOAT NOT NULL, 
	unit VARCHAR(16) NOT NULL, 
	horizon_m INTEGER NOT NULL, 
	latency_ms FLOAT, 
	request_id VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_prediction UNIQUE (well_id, depth_m, model_id, target), 
	FOREIGN KEY(well_id) REFERENCES wells (well_id) ON DELETE CASCADE, 
	FOREIGN KEY(model_id) REFERENCES model_registry (model_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_predictions_depth_m ON predictions (depth_m);
CREATE INDEX IF NOT EXISTS ix_predictions_well_id ON predictions (well_id);
