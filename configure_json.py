from firewall_configurator import PipelinePaths, run_pipeline


DEFAULT_PATHS = PipelinePaths(
    capability_file_path="更新版eKitEngine USG6000F-S原子化设备功能.md",
    requirement_file_path=r"huawei/安全防护/配置每IP新建连接限速和新建会话抑制.docx",
    output_cfg_path="Config/配置每IP新建连接限速和新建会话抑制_Config4.cfg",
    output_json_path="Config/配置每IP新建连接限速和新建会话抑制_Config4.json",
    device_type="huawei_usg6000f",
)


def main() -> None:
    try:
        result = run_pipeline(DEFAULT_PATHS)
        print("\n========== [最终代码预览] ==========\n")
        print(result.final_script)
    except Exception as error:
        print(f"\n运行发生严重异常: {error}")


if __name__ == "__main__":
    main()
