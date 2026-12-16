
"""
AWS Lambda entry point for hourly IoT sensor aggregation.
"""

import traceback

from aggregation import aggregate_sensor_data


def lambda_handler(event, context):

    print("Starting hourly sensor aggregation...", flush=True)

    try:
        aggregate_sensor_data()

        print("Hourly aggregation completed successfully.", flush=True)

        return {
            "statusCode": 200,
            "body": "Hourly aggregation completed."
        }

    except Exception as e:

        print(f"Hourly aggregation failed: {e}", flush=True)

        traceback.print_exc()

        # Raise the exception so Lambda recognizes the invocation as failed
        raise
