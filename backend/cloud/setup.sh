#!/bin/bash

dnf update -y
dnf install python3-pip -y

pip3 install fastapi uvicorn boto3

systemctl daemon-reload
systemctl enable receiver
systemctl restart receiver