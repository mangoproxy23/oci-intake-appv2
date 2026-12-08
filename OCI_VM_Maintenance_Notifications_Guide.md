## What this setup does

The OCI Events rule listens for the following Compute event:

```text
com.oraclecloud.computeapi.schedulemaintenance
```

When OCI schedules maintenance, the rule sends the event to an OCI Notifications topic. Every **confirmed email subscription** on that topic receives the notification.

> **Important:** This is an advance-maintenance alert. It is not a notification that a live migration has already begun.

## Part 1: Create the email destination

1. Sign in to the **OCI Console**.
2. Open **Developer Services** and then **Notifications**.
3. Select **Topics**.
4. Select the compartment where you want to create the notification topic.
5. Select **Create topic**.
6. Enter a topic name, such as:

```text
vm-maintenance-alerts
```

7. Select **Create**.
8. Open the new topic.
9. Select **Create subscription**.
10. Select **Email** as the subscription protocol.
11. Enter the team or on-call email address.
12. Select **Create**.
13. Open the confirmation email sent by OCI and select **Confirm subscription**.

> **Important:** The topic cannot deliver email until the recipient confirms the subscription.

## Part 2: Create the Events rule

1. Open **Observability & Management**.
2. Open **Events Service** and then **Rules**.
3. Select the compartment that contains the VMs.
4. Select **Create rule**.
5. Enter the following values:

| Field | Value |
| --- | --- |
| Display name | `VM scheduled maintenance alerts` |
| Description | `Email alert when OCI schedules VM maintenance` |

6. Under **Rule conditions**, select **Add event type**.
7. Select the following values:

| Field | Value |
| --- | --- |
| Service name | `Compute` |
| Event type | `Instance - Schedule Maintenance` |

8. Do **not** add a VM OCID or a `resourceId` attribute. The rule will therefore apply to **every VM** in the selected compartment.
9. Do **not** select these event types for the advance alert:

```text
Instance - Live Migration Begin
Instance - Live Migration End
Instance Maintenance Event - Begin
Instance Maintenance Event - End
Instance - Preemption Action
```

10. Under **Actions**, choose **Notifications**.
11. Select the compartment that contains the topic.
12. Select the topic created in Part 1:

```text
vm-maintenance-alerts
```

13. Confirm that the action is **enabled**.
14. Select **Create rule**.

## Part 3: Configure each VM to request maintenance notification

For each VM where you want OCI to provide advance maintenance notice:

1. Open **Compute** and then **Instances**.
2. Select the VM.
3. Select **More actions** and then **Edit**.
4. Open **Advanced options**.
5. Open **Availability configuration**.
6. Under **Live migration**, select:

```text
Send maintenance notification
```

7. Select **Save changes**.

## How to interpret the alert

The scheduled-maintenance event includes the affected VM and maintenance details. A typical event contains fields like these:

```json
{
  "eventType": "com.oraclecloud.computeapi.schedulemaintenance",
  "data": {
    "compartmentId": "ocid1.compartment.oc1..YOUR_COMPARTMENT_OCID",
    "resourceName": "my-vm",
    "resourceId": "ocid1.instance.oc1.YOUR_REGION.YOUR_VM_ID",
    "additionalDetails": {
      "maintenanceDate": "2026-09-10 22:07:33.0",
      "maintenanceType": "Reboot"
    }
  }
}
```

`maintenanceDate` identifies the planned maintenance time. `resourceId` identifies the affected VM.

> **Important:** The scheduled-maintenance event does not contain the authoritative `instanceAction` field.

To see the action OCI will perform, open **Compute**, then **Instance Maintenance**, and select the matching maintenance record. The maintenance record can show values such as:

```text
REBOOT_MIGRATION
NONE
STOP
TERMINATE
```

`REBOOT_MIGRATION` means OCI will stop the VM, move it to healthy hardware, and restart it. This has a short but real outage.

## Live migration compared with reboot migration

| Action | Result | Expected downtime |
| --- | --- | --- |
| **Live migration** | OCI moves the running VM to healthy hardware. | Usually only a very brief pause. |
| **Reboot migration** | OCI stops the VM, moves it, and starts it again. | A short service outage. |

If **Send maintenance notification** is selected, OCI gives you time to proactively reboot-migrate the VM. If you do not do so, OCI live-migrates the VM when possible. If live migration is not possible, OCI uses the appropriate fallback action for the shape.

## Verification checklist

1. Confirm the email subscription is **Confirmed**.
2. Confirm the Events rule is **Enabled**.
3. Confirm the action points to the correct Notifications topic.
4. Confirm the rule is created in the compartment containing the VMs.
5. Confirm **Send maintenance notification** is set on the VMs that require advance notice.
6. Use **Validate rule** in the Events rule editor to confirm the sample event matches.

## Official OCI references

1. [Services that Produce Events](https://docs.oracle.com/en-us/iaas/Content/Events/Reference/eventsproducers.htm)
2. [Setting Instance Availability During Maintenance Events](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/edit-maintenance-recovery-action.htm)
3. [Managing Maintenance Events](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/managing-maintenance-events.htm)
