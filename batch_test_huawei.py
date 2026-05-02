from firewall_configurator.batch_runner import (
    ALL_HUAWEI_CASES,
    run_huawei_full_batch,
)


def main() -> None:
    output_dir = run_huawei_full_batch()
    print(
        f"Huawei full batch completed for {len(ALL_HUAWEI_CASES)} cases. "
        f"Results: {output_dir}"
    )


if __name__ == "__main__":
    main()
