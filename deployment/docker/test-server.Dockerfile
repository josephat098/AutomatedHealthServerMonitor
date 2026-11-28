# ==============================================================================
# Isolated Linux SSH Server for Safe Lab / Testing / Demonstration Environment
# ==============================================================================
FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    openssh-server \
    sudo \
    procps \
    iproute2 \
    curl \
    python3 \
    && rm -rf /var/lib/apt/lists/*

# Setup SSH Server configuration
RUN mkdir /var/run/sshd
RUN useradd -rm -d /home/monitor_user -s /bin/bash -g root -G sudo -u 1000 monitor_user
RUN echo 'monitor_user:MonitorTestPass123!' | chpasswd

# Setup authorized keys directory
RUN mkdir -p /home/monitor_user/.ssh && chmod 700 /home/monitor_user/.ssh
RUN chown -R monitor_user:root /home/monitor_user

EXPOSE 22

CMD ["/usr/sbin/sshd", "-D"]
