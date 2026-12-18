# Data Retention and Backup Policy

## Retention periods

Raw instrument data is kept for 7 years. Final reports are kept for 10 years. The audit
log, which records every data export and deletion, is kept for 3 years.

## Backups

The system backs up all data every night at 02:00. Nightly backups are kept for 35 days.
Once a week a copy goes to the secondary data center. The restore procedure is tested
twice a year, and the target restore time is 4 hours.

## Security

Data at rest is encrypted with AES-256. Access is role-based, and the Quality Manager
reviews who has access every quarter.

## Deletion

Deleting customer data needs written approval from both the Data Owner and the Quality
Manager. Personal data of staff is removed 12 months after they leave the company.

## Customer requests

A customer can ask for an export of their data in CSV or JSON. We deliver it within
14 days.
