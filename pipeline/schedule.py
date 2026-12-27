import subprocess

import dagster as dg

from pipeline.export import export
from pipeline.load import update


@dg.op(out=dg.Out(dg.Nothing))
def update_filings():
    update()


# these always run, so a build that failed last week gets another go
@dg.op(ins={"updated": dg.In(dg.Nothing)}, out=dg.Out(dg.Nothing))
def build_tables():
    subprocess.run(["dbt", "build", "--project-dir", "dbt", "--profiles-dir", "dbt"], check=True)


@dg.op(ins={"built": dg.In(dg.Nothing)})
def export_tables():
    export()


@dg.job
def weekly_update():
    export_tables(build_tables(update_filings()))


# sunday morning, when nothing new is being filed
weekly = dg.ScheduleDefinition(
    job=weekly_update, cron_schedule="0 8 * * 0", execution_timezone="America/New_York"
)

defs = dg.Definitions(jobs=[weekly_update], schedules=[weekly])
