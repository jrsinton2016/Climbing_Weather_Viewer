# Stage 1: build
FROM public.ecr.aws/lambda/python:3.11 AS builder

RUN yum install -y gcc gcc-c++ && yum clean all

COPY requirements.txt .
RUN pip install -r requirements.txt --target /install

# Stage 2: final image
FROM public.ecr.aws/lambda/python:3.11

COPY --from=builder /install ${LAMBDA_TASK_ROOT}

COPY main.py ${LAMBDA_TASK_ROOT}
COPY Climbing_Weather_Data.py ${LAMBDA_TASK_ROOT}
COPY Weather_Data.py ${LAMBDA_TASK_ROOT}

CMD ["main.lambda_handler"]