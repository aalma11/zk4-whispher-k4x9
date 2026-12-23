"""EXAMPLE content script (AP/AR Rejection File, Version-2 depth). Shows how the helper library is used.
A new integration gets its own script of this shape: same section order, content taken from its IAR.

    python3 build_tdd_example.py <figures_dir> <out.docx>
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from tdd_helpers import *
import tdd_helpers as T

FIGDIR = sys.argv[1].rstrip('/') + '/'
OUT = sys.argv[2]
V = 2                                    # 2 = the chosen depth (adapter tables, SQL, key variables, pseudo flow)
doc = new_document(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates', 'tdd_base.docx'))

# =====================================================================
# COVER
# =====================================================================
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run(p, 'Technical Design Document', 20, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = run(p, '10128 OIC Resiliency — AP/AR Rejection File', 13, bold=True, color=NAVY); r.add_break()
run(p, 'Import Payables Invoices | Import AutoInvoice', 13, bold=True, color=NAVY)
doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run(p, 'ACI_AP_AR_Rejection_File  |  Scheduled Ad Hoc Integration (name TBC)', 11)
doc.add_paragraph(); doc.add_paragraph()

h2('Version History')
table(['Date', 'Project / Ticket', 'Version', 'Change Description', 'Owner'],
      [['2026-12-23', '10128', '0.%d' % V, 'Technical design of the AP/AR Rejection File integration, including the retry logic, self-healing and ad hoc run processes', 'Togs Almario']],
      [1.0, 1.1, 0.7, 2.5, 1.2])

# =====================================================================
# 1. DOCUMENT PURPOSE
# =====================================================================
h1('1. Document Purpose')
para('This document describes the technical design of the AP/AR Rejection File integration (ACI_AP_AR_Rejection_File). '
     'The integration runs after Import Payables Invoices (AP) and Import AutoInvoice (AR). It produces the import report and the rejected '
     'invoices file, and sends the rejected invoice records to Kafka in batches.', indent_first=True)
para('Each part of the flow is shown on a screenshot of the process diagram. The recovery processes added under the OIC Resiliency project '
     '(retry logic, self-healing and ad hoc run) are described in Section 5; their complete design is in the separate recovery TDD.', indent_first=True)
label('Related material:')
bullets([
    ('Process diagram (Visio): ', 'AP_AR_Rejection_File_Process_Flow.vsdx, delivered together with this document. All figures are taken from it.'),
    ('Recovery TDD: ', 'AP_AR_Rejection_Recovery_TDD.docx, the complete design of retry logic, self-healing and ad hoc run.')])

# =====================================================================
# 2. SOLUTION OVERVIEW
# =====================================================================
h1('2. Solution Overview')
para('ACI_AP_AR_Rejection_File is an OIC app-driven subscriber integration. It subscribes to the event IMPORTPA_AUTOINVO_REJECTIO_EVENT. '
     'The event is published by the Import Payables and AutoInvoice callbacks after each import job, and also by a scheduled ad hoc integration.',
     indent_first=True)
para('For each event the integration does the following:', keep=True)
numbered([
    'Records the run in the process instance table.',
    'On a normal run, downloads the import job report, runs the rejected invoices report, writes both files to SFTP and loads the rejected invoices into a staging table.',
    'Claims any stuck records left by earlier failed runs.',
    'Pushes the staged records to a Kafka topic in batches, records each batch in a tracking table and deletes it from staging.',
    'Releases the records of failed batches, raises one incident ticket if any batch failed, and sets the final run status.'])

h2('2.1 Integration Identification')
rows = [['Integration', 'ACI_AP_AR_Rejection_File'],
        ['Project code and version', 'ACI_AP_AR_REJECT_FILE_SUB, 01.00.0000'],
        ['Pattern', 'App-driven orchestration (event subscriber)'],
        ['Trigger', 'Event IMPORTPA_AUTOINVO_REJECTIO_EVENT (fire-and-forget, the publisher does not wait)'],
        ['Interfaces', 'INT53 = Import Payables Invoices (AP), INT37 = Import AutoInvoice (AR)'],
        ['Event publishers', 'Normal run: Import Payables and AutoInvoice callbacks (P_Adhoc_Run = N).\nAd hoc run: scheduled ad hoc integration (P_Adhoc_Run = Y).'],
        ['Output', 'Import job report (zip) and rejected invoices file on SFTP; rejected invoice records on a Kafka topic; incident ticket on failure']]
if V == 2:
    rows += [['Fault handling', 'Global fault handler for the whole run; own fault handlers for PushDataToKafkaScope and for the post-Kafka retry scope'],
             ['Run mode', 'Switch RunMode with one route, NormalRun (P_Adhoc_Run != Y). An ad hoc run skips the route.']]
kv_table(rows)

h2('2.2 Connections')
table(['Connection', 'Used for'],
      [['ABS_DBADAPTER (Oracle DB)', 'Staging table, Kafka tracking table, job history lookup, process instance procedures, recovery updates.'],
       ['ABS_SFTP', 'Reads the ERP user file. Writes the report zip and the rejected invoices file.'],
       ['ABS_BIPSOAPADAPTER', 'Runs the BI Publisher reports (import job output, rejected invoices).'],
       ['ABS_BIPSCHEDULESERVICE', 'Reads the report output information and downloads the report documents.'],
       ['ABS_KAFKA_API_INVOKE (REST)', 'Pushes each batch to the Kafka topic through the Kafka proxy.'],
       ['Local integration (ErrorHandlerService)', 'Creates the incident ticket (error handler integration, /errorhandler/create).'],
       ['Application event connection', 'Subscribes to the rejection file event.']],
      [2.4, 4.1], bold_first_col=True)

h2('2.3 Configuration (Lookups)')
table(['Lookup', 'Values used', 'Example (DEV)'],
      [['ACI_CALLBACK_LOOKUP', 'Report path, Kafka topic name, batch size, per interface', 'Batch size: INT53 = 23000, INT37 = 1000'],
       ['ABS_InboundLookup', 'RetryLimit and RetryWaitInSeconds, per interface', '3 attempts, 10 seconds']],
      [1.9, 2.6, 2.0], bold_first_col=True)

nxt = 4
if V == 2:
    h2('2.4 Key Variables')
    table(['Variable', 'Set by', 'Purpose'],
          [['P_Main_Interface_Id', 'Event', 'INT53 (AP) or INT37 (AR). Selects the lookup values and the records.'],
           ['P_Main_Instance_Id', 'Event', 'Instance id of the publishing integration. Stored on staging rows and tracking rows.'],
           ['P_Adhoc_Run', 'Event', 'Y = ad hoc run. N = normal run. Decides the RunMode route.'],
           ['GBL_Instance_Id', 'Set up', 'Run id. The OIC flow id of the current subscriber run.'],
           ['Batch_Size', 'Set up / batch assign', 'Batch size from the lookup, capped to the available record_id range.'],
           ['Batch_Start, max_rec', 'Batch assign', 'Current batch start and the highest record_id. The loop runs while Batch_Start <= max_rec.'],
           ['GBL_Kafka_Error_Flag', 'Set up, fault handler', "N at the start. Set to Y when a batch fails. Checked after the loop."],
           ['GBL_Retry_Limit, GBL_Retry_Wait_In_Secs', 'Set up', 'Retry limit and wait seconds from ABS_InboundLookup.'],
           ['Retry_Count, Retry_Success', 'Retry logic', "Attempt counter and success flag of the post-Kafka stage. Reset for every batch."]],
          [2.1, 1.4, 3.0], bold_first_col=True)
    nxt = 5

h2('2.%d Process Diagram' % nxt)
para('Figure 1 shows the complete flow on one page: the ad hoc integration (top), the subscriber with its normal run steps, recovery steps and '
     'batch loop (middle), and the global fault handler (bottom). Section 4 shows each part larger. Colour coding: green = self-healing step, '
     'red = retry logic, yellow = ad hoc run step or assign / IF / switch, blue = WHILE / SCOPE.')
page_break()
fig(FIGDIR + 'fig_full.png', None, 'AP/AR Rejection File: process flow (source: AP_AR_Rejection_File_Process_Flow.vsdx)', height=8.7)

# =====================================================================
# 3. TECHNICAL OVERVIEW
# =====================================================================
h1('3. Technical Overview').paragraph_format.page_break_before = True
h2('3.1 Key Concepts')
table(['Term', 'Meaning'],
      [['Staging table', 'fusionintegration.abs_invalid_document_ack_tbl. Rejected invoice records wait here until they are pushed to Kafka, tracked and deleted.'],
       ['Run id (instance_id)', 'The id of the current subscriber run (OIC flow id). It marks the staging rows owned by the run.'],
       ['Main instance id', 'The instance id of the integration that published the event (P_Main_Instance_Id). Stored with the staging rows and the Kafka tracking rows.'],
       ['Batch', 'A window of record_id values. The size comes from the lookup and is capped to the available range. Each pass of the WHILE loop handles one batch.'],
       ['Stuck record', 'A staging row with instance_id = NULL. A failed run released it; the next run claims it.'],
       ['KafkaError flag', 'Set to Y when a batch fails. After the loop it causes one incident ticket for the run.'],
       ['P_Adhoc_Run', 'Event field. Y = ad hoc run (report and staging load are skipped). N = normal run.']],
      [1.9, 4.6], bold_first_col=True)

h2('3.2 Assumptions')
arows = [['1', 'The callbacks publish the event after the import job has finished and always send P_Adhoc_Run = N as a constant.'],
         ['2', 'Settings that differ by environment or interface (batch size, report path, topic, retry limit and wait) are kept in the lookups, not in the integration.'],
         ['3', 'Staging rows carry a sequence-based record_id, which is used to cut the batch windows.'],
         ['4', 'The Kafka tracking insert can be repeated safely, because the retry logic may run it again after it succeeded.'],
         ['5', 'The Kafka consumers tolerate a batch that is pushed again after an earlier failed run.'],
         ['6', 'The existing error handler integration (incident ticket) and the process instance procedures are reused unchanged.']]
if V == 2:
    arows += [['7', 'The batch range comes from the MIN and MAX record_id of the interface in staging. A window without records is possible and is treated as a failed batch.'],
              ['8', 'Recovery has no attempt limit: a stuck record is claimed on every run until it is processed.'],
              ['9', 'AP (INT53) and AR (INT37) share the staging table. Every query filters on interface_id so the two never mix.']]
table(['ID', 'Description'], arows, [0.5, 6.0])

# =====================================================================
# 4. PROCESS DESIGN
# =====================================================================
h1('4. Process Design').paragraph_format.page_break_before = True
para('Each sub-section covers one part of the flow in Figure 1, with a screenshot of that part of the diagram.', indent_first=True)

def adapters(rows):
    label('Adapter invocations:')
    table(['Invocation', 'Connection', 'Operation / purpose'], rows, [1.9, 1.5, 3.1], bold_first_col=True)

# ---- 4.1
h2('4.1 Trigger and Set Up')
fig(FIGDIR + 'fig_trigger.png', 6.5, 'Trigger, event and set up')
label('Flow description:')
numbered([
    'The scheduled ad hoc integration publishes the event once per interface (INT53, INT37) with P_Adhoc_Run = Y. On a normal run, the Import Payables or AutoInvoice callback publishes the same event with P_Adhoc_Run = N.',
    'The subscriber receives the event.',
    'Set up reads the lookups (report path, topic, batch size, retry limit and wait), sets the run id to the OIC flow id and sets the KafkaError flag to N.',
    'InsertProcessInstance writes the run to the process instance table.'])
label('Key event fields:')
table(['Field', 'Description'],
      [['P_Main_Interface_Id', 'INT53 (AP) or INT37 (AR). Selects the records, the report settings and the lookup values.'],
       ['P_Main_Instance_Id', 'Instance id of the publishing integration. Stored with the staging rows and used on the Kafka tracking rows.'],
       ['P_Adhoc_Run', 'Y = ad hoc run, N = normal run. Decides whether the report and staging load run.'],
       ['Other fields', 'P_Integration_Name, P_Business_Object, P_Dynamic_Log_Path and the P_Email_* fields carry the publisher context for logging and notification.']],
      [1.9, 4.6], bold_first_col=True)
if V == 2:
    adapters([['Event subscription', 'Application event connection', 'Receives IMPORTPA_AUTOINVO_REJECTIO_EVENT.'],
              ['InsertProcessInstance', 'ABS_DBADAPTER', 'Stored procedure INSERT_PROCESS_INSTANCE. Creates the process instance record for the run.']])

# ---- 4.2
h2('4.2 Normal Run: Reports and Staging Load')
fig(FIGDIR + 'fig_switch_a.png', 6.5, 'Switch RunMode, NormalRun route: ERP user file, import job id and import job report')
fig(FIGDIR + 'fig_switch_b.png', 6.5, 'Switch RunMode, NormalRun route: rejected invoices report, staging load and SFTP file')
label('Flow description (Switch RunMode has one route, NormalRun, with the condition P_Adhoc_Run != Y; an ad hoc run skips it and continues at 4.3):')
numbered([
    'GetERPUserFile reads the ERP user details file from SFTP.',
    'GetImportInvoicesJobId finds the import job id (Import Payables Invoices or Import AutoInvoice) in the job history table.',
    'ProcessImportJobIdReport runs the BI Publisher report for the import job, downloads each report document, zips them and writes the zip to SFTP.',
    'RunRejectedInvoicesRpt runs the rejected invoices report.',
    'InsertRejectedInvoices loads the rejected invoice rows into the staging table, with the run id and the main instance id.',
    'RejectedInvoicesToSftp writes the rejected invoices file to SFTP.'])
if V == 2:
    adapters([['GetERPUserFile', 'ABS_SFTP', 'Reads the ERP user details file.'],
              ['GetImportInvoicesJobId', 'ABS_DBADAPTER', 'Select on abs_job_history_tbl by callback id. Job name Import Payables Invoices (AP) or Import AutoInvoice (AR).'],
              ['RunGetImportEssIdRpt', 'ABS_BIPSOAPADAPTER', 'runReport. Report that lists the output of the import job.'],
              ['GetBipReportOutput', 'ABS_BIPSCHEDULESERVICE', 'getScheduledReportOutputInfo. Lists the output documents.'],
              ['GetBipReportData, WriteBipReportPDF', 'ABS_BIPSCHEDULESERVICE, stage file', 'For each output document: getDocumentData, then the document is written as a PDF to the stage area.'],
              ['ZipReportFiles, WriteZipToSFTP', 'Stage file, ABS_SFTP', 'Zips the documents and writes the zip to SFTP.'],
              ['RunRejectedInvoicesRpt, ReadRejectedInvoices', 'ABS_BIPSOAPADAPTER, stage file', 'runReport for the rejected invoices. The output is read from the stage area.'],
              ['InsertRejectedInvoices', 'ABS_DBADAPTER', 'Inserts the rows into the staging table: instance_id = run id, scheduledinstanceid = P_Main_Instance_Id, interface_id = P_Main_Interface_Id.'],
              ['RejectedInvoicesToSftp', 'ABS_SFTP', 'Writes the rejected invoices file.']])
    para('Error handling in this part: none of these steps has its own fault handler. A failure reaches the global fault handler (4.6).')

# ---- 4.3
h2('4.3 Recover Stuck Records and Batch Range')
fig(FIGDIR + 'fig_recover.png', 5.6, 'RecoverStuckRecords, GetMinMaxRecord and first batch values')
label('Flow description:')
numbered([
    'RecoverStuckRecords claims the stuck rows of the interface (instance_id IS NULL) for the current run. This is the self-healing step that recovers records of earlier failed runs.',
    'GetMinMaxRecord reads the lowest and highest record_id in staging for the interface.',
    'The batch size from the lookup is capped to the available range, and the first batch start and end values are assigned.'])
if V == 2:
    adapters([['RecoverStuckRecords', 'ABS_DBADAPTER', 'Update on the staging table.'],
              ['GetMinMaxRecord', 'ABS_DBADAPTER', 'Select of MIN and MAX record_id for the interface.']])
    label('SQL:')
    code(['-- RecoverStuckRecords',
          'update fusionintegration.abs_invalid_document_ack_tbl',
          '   set instance_id = :p_instance_id',
          ' where interface_id = :p_interface_id',
          '   and instance_id is null',
          '',
          '-- GetMinMaxRecord',
          'select min(record_id), max(record_id)',
          '  from fusionintegration.abs_invalid_document_ack_tbl',
          ' where interface_id = :interface_id'], size=8)
    para('Because the range is taken per interface, a window between two record ids can contain no records. Such a window fails as an empty batch and is handled like any failed batch (see Section 6).')

# ---- 4.4
h2('4.4 Batch Processing to Kafka')
fig(FIGDIR + 'fig_loop_a.png', 6.5, 'WHILE loop: PushDataToKafkaScope with the retry logic')
fig(FIGDIR + 'fig_loop_b.png', 5.0, 'WHILE loop: thrown fault, fault handler and next batch values')
para('The WHILE loop runs while the batch start is not greater than the highest record_id. Every pass handles one batch inside PushDataToKafkaScope.')
label('Flow description:')
numbered([
    'GetBatchDetails reads the records of the batch as JSON.',
    'PushDataToKafkaTopic sends the batch to the Kafka topic through the Kafka REST proxy.',
    'Retry logic: InsertIntoKafkaTrackTbl records the batch and DeleteProcessedRecords removes it from staging. If either fails, the retry count is increased and the flow waits before the next attempt. The loop stops at the first success or at the retry limit from the lookup.',
    'If the batch is still not successful after the retry limit, a Throw New Fault (TRACK_PURGE_FAILED) is raised.',
    'The fault handler of the scope catches a push failure or the thrown fault and sets the KafkaError flag to Y. The failed batch stays in staging.',
    'The next batch values are assigned and the loop continues. A failed batch does not stop the run.'])
if V == 2:
    adapters([['GetBatchDetails', 'ABS_DBADAPTER', 'Select of the batch records as JSON. One query for AP (INT53) and one for AR, combined with a union, filtered on interface_id and the record_id window.'],
              ['PushDataToKafkaTopic', 'ABS_KAFKA_API_INVOKE', 'REST call that pushes the batch to the Kafka topic. Returns the Kafka offsets.'],
              ['InsertIntoKafkaTrackTbl', 'ABS_DBADAPTER', 'Insert of the tracking row: instance_id = P_Main_Instance_Id, integration_id = P_Main_Interface_Id, start and end of the batch, Kafka offsets.'],
              ['DeleteProcessedRecords', 'ABS_DBADAPTER', 'Delete of the batch from staging by interface_id and the record_id window.']])
    label('Retry logic settings:')
    table(['Setting', 'Value'],
          [['Loop condition', "Retry_Success = 'N' and Retry_Count < GBL_Retry_Limit"],
           ['Fault inside the retry scope', 'Retry_Count = Retry_Count + 1, then Wait GBL_Retry_Wait_In_Secs'],
           ['After the loop', "If Retry_Success is still 'N', Throw New Fault with code TRACK_PURGE_FAILED"],
           ['Source of the values', 'RetryLimit and RetryWaitInSeconds in ABS_InboundLookup, per interface (DEV: 3 attempts, 10 seconds)']],
          [2.2, 4.3], bold_first_col=True)

# ---- 4.5
h2('4.5 Completion')
fig(FIGDIR + 'fig_release.png', 6.5, 'ReleaseStuckRecords, incident ticket and final status')
label('Flow description:')
numbered([
    'ReleaseStuckRecords sets instance_id to NULL on the rows the run still owns. These are the rows of the failed batches, which the next run will claim.',
    'If the KafkaError flag is Y, ErrorHandlerService creates one incident ticket for the run.',
    'SetInstanceStatus updates the process instance record and the flow ends.'])
if V == 2:
    adapters([['ReleaseStuckRecords', 'ABS_DBADAPTER', 'Update on the staging table.'],
              ['ErrorHandlerService', 'Local integration', 'Creates the incident ticket (/errorhandler/create).'],
              ['SetInstanceStatus', 'ABS_DBADAPTER', 'Stored procedure UPDATE_PROCESS_INSTANCE. Sets the final status of the run.']])
    label('SQL:')
    code(['-- ReleaseStuckRecords',
          'update fusionintegration.abs_invalid_document_ack_tbl',
          '   set instance_id = null',
          ' where instance_id = :p_instance_id',
          '   and interface_id = :p_interface_id'], size=8)

# ---- 4.6
h2('4.6 Global Fault Handler')
fig(FIGDIR + 'fig_gf.png', 6.5, 'Global fault handler')
para('Any failure outside the batch fault handler (for example in the report steps, the staging load or the range queries) reaches the global fault handler. '
     'It releases the rows still owned by the run, sets the process instance to ERROR, creates the incident ticket and stops the flow. '
     'The ERROR status is kept even if a later step reports success.')
if V == 2:
    adapters([['ReleaseStuckRecords (GFReleaseStuckRecs)', 'ABS_DBADAPTER', 'Same update as in 4.5. If the failure happened before the staging load, no rows are owned by the run and nothing is updated.'],
              ['SetInstanceErrorStatus', 'ABS_DBADAPTER', 'Stored procedure UPDATE_PROCESS_INSTANCE with the ERROR status.'],
              ['ErrorHandlerService', 'Local integration', 'Creates the incident ticket with the fault details.']])

# =====================================================================
# 5. RECOVERY PROCESSES
# =====================================================================
h1('5. Recovery Processes').paragraph_format.page_break_before = True
para('Three processes were added under the OIC Resiliency project so that a failed run no longer leaves records unprocessed. '
     'They are part of the flow described in Section 4; this section shows how they fit together. The complete design is in the recovery TDD.', indent_first=True)
table(['Process', 'Problem it solves', 'Where in the flow', 'Behaviour'],
      [['Retry Logic', 'The Kafka push worked but the tracking insert or staging delete failed.',
        'Inside PushDataToKafkaScope, after the push (red container, Section 4.4)',
        'Insert and delete are retried together, with a wait between attempts. After the limit, TRACK_PURGE_FAILED is thrown.'],
       ['Self-Healing', 'Records of a failed batch or run stay in staging and are never processed.',
        'RecoverStuckRecords before the loop, ReleaseStuckRecords after the loop and in the global fault handler (green steps)',
        'Failed rows are released (instance_id = NULL). The next run claims and processes them. There is no attempt limit.'],
       ['Ad Hoc Run', 'The next data-driven run can be hours away.',
        'Scheduled ad hoc integration (first section of the diagram) and the RunMode switch',
        'The scheduled integration publishes the event with P_Adhoc_Run = Y. The subscriber skips the report and staging load and recovers the stuck records.']],
      [1.0, 1.7, 1.9, 1.9], bold_first_col=True)

h2('5.1 Retry Logic')
fig(FIGDIR + 'fig_retry.png', 3.6, 'Retry logic container')
if V == 1:
    para('The retry limit and the wait time are read from ABS_InboundLookup per interface. The tracking insert must be safe to repeat (Assumption 4). '
         'The Kafka push itself is never repeated inside a run, so a retry cannot create duplicate Kafka messages.')
else:
    para('When the Kafka push succeeds but the tracking insert or the staging delete fails, the batch is half done: Kafka has the data, but the batch is not recorded or purged. '
         'The retry logic repeats the two follow-up steps so that a short database problem does not leave the batch stuck.')
    label('How it works:')
    numbered([
        "After the push, Retry_Count is set to 0 and Retry_Success to 'N'.",
        "The loop runs while Retry_Success = 'N' and Retry_Count < GBL_Retry_Limit. Each pass runs the scope KafkaTracking_DeleteStaging.",
        "Main: InsertIntoKafkaTrackTbl, then DeleteProcessedRecords, then Retry_Success = 'Y'. The loop ends.",
        'Fault (either invoke failed): Retry_Count is increased by 1 and the flow waits GBL_Retry_Wait_In_Secs seconds.',
        "After the loop, if Retry_Success is still 'N', Throw New Fault (TRACK_PURGE_FAILED, reason: post-Kafka commit failed after the maximum number of attempts).",
        'The fault handler of PushDataToKafkaScope catches the thrown fault and sets the KafkaError flag to Y.'])
    label('Design decisions:')
    bullets([
        ('One retry unit. ', 'Insert and delete are retried together. Retrying them separately could leave a batch tracked but not purged, and it would be pushed again on the next run.'),
        ('Child scope. ', 'The retry loop sits inside PushDataToKafkaScope so it can read the batch records and the Kafka results of the current batch.'),
        ('Shared counter. ', 'One attempt counter serves both steps.'),
        ('No retry of the push. ', 'The Kafka push is never repeated inside a run, so a retry cannot create duplicate Kafka messages.'),
        ('Idempotent insert. ', 'A retry runs the tracking insert again even if it already succeeded, so it must not create duplicate tracking rows (Assumption 4).')])

h2('5.2 Self-Healing')
if V == 1:
    para('Every staging row is owned by a run through instance_id. A row with instance_id = NULL is stuck. RecoverStuckRecords (Section 4.3) claims the stuck rows '
         'of the interface at the start of a run. ReleaseStuckRecords (Section 4.5) releases the rows still owned by the run at the end, and the global fault handler '
         '(Section 4.6) releases them after a run-level failure. All queries filter on interface_id, so AP (INT53) and AR (INT37) records never mix.')
else:
    para('A batch that fails stays in staging under the failed run\'s instance_id, and no later run looks for it. Self-healing hands every unprocessed record back to the next run '
         'using two small updates and no change to the batch loop.')
    table(['Row state', 'instance_id', 'Meaning'],
          [['Owned', 'Run id of the running instance', 'Being processed by that run. Other runs do not touch it.'],
           ['Stuck', 'NULL', 'Released by a failed run. Waiting for the next run to claim it.'],
           ['Processed', '(row deleted)', 'Pushed, tracked and deleted from staging.']],
          [1.1, 2.4, 3.0], bold_first_col=True)
    label('How it works:')
    numbered([
        'RecoverStuckRecords (Section 4.3) claims the stuck rows of the interface at the start of every run.',
        'The batch loop processes the claimed rows together with the new rows. A successful batch is deleted. A failed batch stays in staging.',
        'ReleaseStuckRecords (Section 4.5) sets instance_id to NULL on the rows the run still owns, which are the failed batches.',
        'In the global fault handler (Section 4.6) the same release runs after a run-level failure.'])
    label('Limits:')
    bullets(['There is no attempt limit. A record that always fails is claimed again on every run and raises an incident each time.',
             'If the release step itself fails or the run crashes, the rows stay owned by the failed run and are not recovered automatically (see Open Items).'])

h2('5.3 Ad Hoc Run')
fig(FIGDIR + 'fig_adhoc.png', 6.5, 'Scheduled ad hoc integration publishing the event')
if V == 1:
    para('The scheduled ad hoc integration (name to be confirmed) publishes the same event, once for INT53 and once for INT37, with P_Adhoc_Run = Y. It can be run on demand '
         'or on an optional schedule. The RunMode switch in the subscriber then skips the report and staging load, so only the recovery and batch steps run. '
         'The callbacks must always send P_Adhoc_Run = N as a constant, because the switch condition uses != and a missing field would skip the NormalRun route.')
else:
    para('A normal run is triggered only when new data arrives, which for AR can be up to a day apart. The ad hoc run lets the stuck records be recovered immediately.')
    label('How it works:')
    numbered([
        'The scheduled ad hoc integration (name to be confirmed) is started on demand (Submit Now) or on an optional schedule.',
        'It publishes IMPORTPA_AUTOINVO_REJECTIO_EVENT once for INT53 and once for INT37 with P_Adhoc_Run = Y.',
        'In the subscriber, the RunMode switch skips the NormalRun route (reports and staging load).',
        'The flow continues with RecoverStuckRecords, the batch loop, ReleaseStuckRecords and the final status, exactly as in a normal run.'])
    label('Design considerations:')
    bullets([
        ('The field must always exist. ', 'The condition is P_Adhoc_Run != Y. If the field is missing, an XPath != comparison is false and the NormalRun route is skipped. Both callbacks must therefore send P_Adhoc_Run = N as a constant.'),
        ('Safe next to a normal run. ', 'Only rows with instance_id IS NULL are claimed, so a running instance keeps its own rows.'),
        ('Reuse. ', 'The ad hoc run uses the same subscriber, so the retry logic and the self-healing steps are not duplicated.'),
        ('Nothing stuck. ', 'If no stuck records exist, the subscriber finds nothing to process and finishes without a push.')])

if V == 2:
    h2('5.4 Consolidated Pseudo Process Flow')
    para('The flow below combines the integration and the three recovery processes in the order they run. Self-healing, retry logic and ad hoc steps are marked.')
    code([
        '// ===== SCHEDULED AD HOC INTEGRATION =====',
        "PUBLISH event (INT53 and INT37), P_Adhoc_Run = 'Y'",
        '',
        '// ===== SUBSCRIBER: ACI_AP_AR_Rejection_File =====',
        'EVENT RECEIVED',
        "ASSIGN run id = flow id, batch size, retry limit and wait from lookups, kafka error flag = 'N'",
        'INVOKE InsertProcessInstance',
        '',
        'SWITCH RunMode                                   // AD HOC: skipped on ad hoc runs',
        "    ROUTE NormalRun: P_Adhoc_Run != 'Y'",
        '        INVOKE GetERPUserFile',
        '        INVOKE GetImportInvoicesJobId',
        '        SCOPE ProcessImportJobIdReport             // report -> zip -> SFTP',
        '        INVOKE RunRejectedInvoicesRpt',
        '        INVOKE InsertRejectedInvoices              // staging, instance_id = run id',
        '        INVOKE RejectedInvoicesToSftp',
        '',
        'INVOKE RecoverStuckRecords                       // SELF-HEALING: claim instance_id IS NULL',
        'INVOKE GetMinMaxRecord',
        'ASSIGN batch start / end = first batch',
        '',
        'WHILE (Batch_Start <= max_rec)',
        '    SCOPE PushDataToKafkaScope',
        '        MAIN',
        '            INVOKE GetBatchDetails',
        '            INVOKE PushDataToKafkaTopic',
        "            ASSIGN Retry_Count = 0, Retry_Success = 'N'",
        "            WHILE (Retry_Success = 'N' AND Retry_Count < GBL_Retry_Limit)   // RETRY LOGIC",
        '                SCOPE KafkaTracking_DeleteStaging',
        '                    MAIN',
        '                        INVOKE InsertIntoKafkaTrackTbl',
        '                        INVOKE DeleteProcessedRecords',
        "                        ASSIGN Retry_Success = 'Y'",
        '                    FAULT',
        '                        ASSIGN Retry_Count = Retry_Count + 1',
        '                        WAIT GBL_Retry_Wait_In_Secs',
        '                END SCOPE',
        '            END WHILE',
        "            IF Retry_Success = 'N'  THROW NEW FAULT   // TRACK_PURGE_FAILED",
        '        FAULT',
        "            ASSIGN GBL_Kafka_Error_Flag = 'Y'",
        '    END SCOPE',
        '    ASSIGN next batch start / end',
        'END WHILE',
        '',
        'INVOKE ReleaseStuckRecords                       // SELF-HEALING: release rows still owned',
        "IF GBL_Kafka_Error_Flag = 'Y'  INVOKE ErrorHandlerService",
        'INVOKE SetInstanceStatus',
        'END',
        '',
        'GLOBAL FAULT HANDLER',
        '    INVOKE ReleaseStuckRecords                   // SELF-HEALING',
        '    INVOKE SetInstanceErrorStatus',
        '    INVOKE ErrorHandlerService',
        '    STOP'])

# =====================================================================
# 6. ERROR HANDLING
# =====================================================================
h1('6. Error Handling')
erows = [['Failure in the set up, report, staging load or range steps', 'Global fault handler', 'Rows released, process instance set to ERROR, incident ticket, flow stops.'],
         ['Kafka push fails for a batch', 'Fault handler of PushDataToKafkaScope', 'KafkaError = Y. The batch stays in staging and the loop continues. Rows are released at the end and an incident ticket is created once.'],
         ['Tracking insert or delete fails after a successful push', 'Retry logic', 'Retried up to the lookup limit with a wait. If all attempts fail, TRACK_PURGE_FAILED is thrown and handled as a failed batch.'],
         ['Batch window has no records (gap in record_id)', 'Fault handler of PushDataToKafkaScope', 'Treated as a failed batch. The run raises one incident ticket in total.'],
         ['Release step fails or the run crashes', 'Not covered', 'Rows can stay owned by the failed run. See Open Items.']]
if V == 2:
    erows[2][2] = 'Retried up to the lookup limit with a wait of GBL_Retry_Wait_In_Secs between attempts. If all attempts fail, TRACK_PURGE_FAILED is thrown and handled as a failed batch. Kafka already has the data, so the batch is pushed again on a later run.'
table(['Scenario', 'Handled by', 'Result'], erows, [2.1, 1.7, 2.7], bold_first_col=True)
if V == 2:
    h2('6.1 Incident Tickets and Run Status')
    bullets([
        ('One ticket for batch failures. ', 'The KafkaError flag is checked once after the loop, so any number of failed batches in one run create one ticket.'),
        ('One ticket for a run-level failure. ', 'The global fault handler creates its own ticket.'),
        ('Run status. ', 'SetInstanceStatus sets the final status. SetInstanceErrorStatus sets ERROR, and the update procedure keeps ERROR once it is set, even if a later call reports success.'),
        ('Next run. ', 'The rows released by a failed run are claimed by the next run, whether it is a normal run or an ad hoc run.')])

# =====================================================================
# 7. DATABASE STRUCTURES
# =====================================================================
h1('7. Database Structures')
if V == 1:
    table(['Table', 'Purpose', 'Key columns / notes'],
          [['fusionintegration.abs_invalid_document_ack_tbl (staging)', 'Rejected invoice records waiting to be pushed to Kafka.',
            'interface_id, instance_id (NULL = stuck), record_id, scheduledinstanceid (main instance id)'],
           ['Kafka tracking table', 'One row per batch pushed to Kafka (written by InsertIntoKafkaTrackTbl).',
            'instance_id (main instance id), integration_id (interface), start_batch, end_batch, Kafka offsets'],
           ['abs_job_history_tbl', 'Read to find the import job id of the callback.', 'callback id, job name (Import Payables Invoices / Import AutoInvoice)'],
           ['ABS_PROCESS_INSTANCE_TBL', 'Status of each run, written by the stored procedures INSERT_PROCESS_INSTANCE and UPDATE_PROCESS_INSTANCE.',
            'The ERROR status is kept once set.']],
          [2.2, 2.2, 2.1], bold_first_col=True)
else:
    h2('7.1 Staging Table')
    para('fusionintegration.abs_invalid_document_ack_tbl holds the rejected invoice records until they are pushed to Kafka. The recovery steps use the columns below; the remaining columns hold the rejection data.')
    table(['Column', 'Description'],
          [['interface_id', 'INT53 (AP) or INT37 (AR). Every query filters on it.'],
           ['instance_id', 'Run id that owns the row. NULL means the row is stuck.'],
           ['record_id', 'Sequence value assigned at insert. Used to cut the batch windows. Not changed by recovery.'],
           ['scheduledinstanceid', 'Main instance id of the integration that published the event. Copied to the tracking row.']],
          [1.9, 4.6], bold_first_col=True)
    h2('7.2 Kafka Tracking Table')
    para('One row per batch pushed to Kafka, written by InsertIntoKafkaTrackTbl.')
    table(['Column', 'Description'],
          [['instance_id', 'Main instance id (P_Main_Instance_Id).'],
           ['integration_id', 'Interface of the batch (P_Main_Interface_Id).'],
           ['start_batch, end_batch', 'First and last record_id of the batch window.'],
           ['Kafka offsets', 'Offsets returned by the Kafka push.']],
          [1.9, 4.6], bold_first_col=True)
    h2('7.3 Other Tables')
    table(['Table', 'Use'],
          [['abs_job_history_tbl', 'Read by GetImportInvoicesJobId to find the import job id by callback id (job name Import Payables Invoices or Import AutoInvoice).'],
           ['ABS_PROCESS_INSTANCE_TBL', 'Status of each run. Written by the stored procedures INSERT_PROCESS_INSTANCE and UPDATE_PROCESS_INSTANCE. The ERROR status is kept once set.']],
          [2.2, 4.3], bold_first_col=True)

# =====================================================================
# 8. END-TO-END FLOW SUMMARY
# =====================================================================
h1('8. End-to-End Flow Summary')
if V == 1:
    srows = [['1', 'Callbacks / scheduled ad hoc integration', 'Publish the event (P_Adhoc_Run = N or Y).', 'Subscriber'],
             ['2', 'ACI_AP_AR_Rejection_File', 'Receives the event, reads the lookups, records the process instance.', 'RunMode switch'],
             ['3', 'NormalRun route (normal run only)', 'Downloads the reports, loads rejected invoices to staging, writes the SFTP files.', 'RecoverStuckRecords'],
             ['4', 'RecoverStuckRecords, GetMinMaxRecord', 'Claims stuck rows and sets the batch range.', 'Batch loop'],
             ['5', 'PushDataToKafkaScope', 'Reads the batch and pushes it to Kafka.', 'Retry logic'],
             ['6', 'Retry logic', 'Tracks the batch and deletes it from staging, with retries.', 'Next batch, or fault handler'],
             ['7', 'ReleaseStuckRecords', 'Releases the rows of failed batches.', 'KafkaError check'],
             ['8', 'ErrorHandlerService', 'If KafkaError = Y, creates one incident ticket.', 'SetInstanceStatus'],
             ['9', 'SetInstanceStatus', 'Sets the final status of the run.', 'End of flow']]
else:
    srows = [['1', 'Scheduled ad hoc integration (ad hoc only)', "Publishes the event for INT53 and INT37 with P_Adhoc_Run = 'Y'.", 'Subscriber'],
             ['2', 'Callbacks (normal run only)', "Publish the event with P_Adhoc_Run = 'N' after the import job.", 'Subscriber'],
             ['3', 'ACI_AP_AR_Rejection_File', 'Receives the event, reads the lookups, sets the run id, records the process instance.', 'RunMode switch'],
             ['4', 'NormalRun route (normal run only)', 'Gets the ERP user file and the import job id, downloads and zips the reports, runs the rejected invoices report, loads staging, writes the SFTP files.', 'RecoverStuckRecords'],
             ['5', 'RecoverStuckRecords', 'Claims the stuck rows of the interface for the run.', 'GetMinMaxRecord'],
             ['6', 'GetMinMaxRecord, batch assign', 'Reads the record_id range and sets the first batch window.', 'Batch loop'],
             ['7', 'PushDataToKafkaScope', 'Reads the batch and pushes it to Kafka.', 'Retry logic, or fault handler on failure'],
             ['8', 'Retry logic', 'Inserts the tracking row and deletes the batch from staging, with retries.', 'Next batch, or Throw New Fault'],
             ['9', 'Fault handler of the scope', 'Sets KafkaError = Y for a push failure or the thrown fault.', 'Next batch'],
             ['10', 'ReleaseStuckRecords', 'Releases the rows of the failed batches.', 'KafkaError check'],
             ['11', 'ErrorHandlerService', 'If KafkaError = Y, creates one incident ticket.', 'SetInstanceStatus'],
             ['12', 'SetInstanceStatus', 'Sets the final status of the run.', 'End of flow']]
table(['Step', 'Component', 'Action', 'Triggers Next'], srows, [0.45, 1.9, 2.8, 1.35])

# =====================================================================
# 9. OPEN ITEMS
# =====================================================================
h1('9. Open Items')
table(['ID', 'Item', 'Note'],
      [['1', 'Scheduled ad hoc integration', 'Name, schedule and the exact run id format are to be confirmed. It is described here from the design; its integration was not reviewed for this document.'],
       ['2', 'Retry limit and wait per environment', 'DEV uses 3 attempts and 10 seconds. Confirm the values for the other environments.'],
       ['3', 'Callbacks must send P_Adhoc_Run = N', 'Required because the RunMode condition uses !=. Confirm both callbacks map a constant.'],
       ['4', 'Release failure or crash', 'Rows left owned by a crashed run are not recovered automatically. A stale-lock step can be considered later.'],
       ['5', 'Kafka tracking table name', 'To be added to Section 7 once confirmed.']],
      [0.45, 2.3, 3.75])

save(OUT, 'Technical Design Document - AP/AR Rejection File')
print('saved', OUT)
