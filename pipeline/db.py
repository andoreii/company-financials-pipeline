import os

import psycopg
from dotenv import load_dotenv

SCHEMA = """
create schema if not exists raw;

create table if not exists raw.raw_companies (
    cik integer primary key,
    ticker text not null,
    name text not null,
    sic text,
    sic_description text,
    fiscal_year_end text,
    latest_accn text,
    latest_filed date
);

create table if not exists raw.raw_company_facts (
    cik integer not null,
    taxonomy text not null,
    label text not null,
    unit text not null,
    period_start date,
    period_end date not null,
    value numeric,
    accn text not null,
    fy integer,
    fp text,
    form text,
    filed date not null,
    frame text
);

create index if not exists raw_company_facts_cik on raw.raw_company_facts (cik);
"""


def connect():
    load_dotenv()
    return psycopg.connect(os.environ["DATABASE_URL"])
