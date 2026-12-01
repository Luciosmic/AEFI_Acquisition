# MCU Link Process

## Responsibility

- Own the serial link to the MCU (COM10) in a process of its own.
- Run the continuous acquisition loop there: one `m<n_avg>` round-trip after another, each raw response timestamped when it comes back.
- Serve every other MCU command of the application (AD9106, ADS131A04, MCU settings) between two samples.

## Rationale

- The acquisition loop must never wait for the application. In the application process it shared Python's global lock with the user interface: on 2026-12-01 the continuous reading dropped from 89 to 30 points per second while the plots redrew, with pauses of 50 to 200 ms.
- A process of its own has its own interpreter: nothing the interface does can delay a sample or its timestamp. A late reader only delays when a sample is published.

## Design

- `run_mcu_link` is the child. It builds the transport (`MCU_SerialCommunicator` by default) and an `ADS131A04Adapter` for `request_raw_sample()` (n_avg read from `mcu_last_config.json`, same working directory as the application).
- Pending requests are served first, then one sample is acquired: a command waits at most one sample.
- Samples go to an unbounded `multiprocessing` queue: the child never blocks on it.
- `McuLinkProcessCommunicator` is the application side. It keeps the `MCU_SerialCommunicator` contract (`connect`, `disconnect`, `send_command`, `port`, `baudrate`, `ser.is_open`), so controllers and configurators are unchanged. It adds `start_stream`, `stop_stream`, `next_raw_sample`.
- Each stream carries a number: samples of a stopped stream still in flight are dropped, never delivered to the next one.
- The child is a daemon: it dies with the application.
- The boundary is commands in, raw timestamped samples out. A loop written in another language (Rust) can replace the child without changing the application.
- Simulated mode keeps the in-process loop (`FakeMCUSerialCommunicator`, field simulation wrapped around the acquisition port).
