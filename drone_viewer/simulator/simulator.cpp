#include "simulator.hpp"

namespace mrover {

    Simulator::Simulator() : Node{"simulator", rclcpp::NodeOptions{}
                                                       .use_intra_process_comms(true)
                                                       .allow_undeclared_parameters(true)
                                                       .automatically_declare_parameters_from_overrides(true)} {
        double saveRate;
        int saveHistory;
        int motorTimeoutMs;
        std::vector<ParameterWrapper> params = {
                {"save_rate", saveRate, 1.0},
                {"save_history", saveHistory, 4096},
                {"motor_timeout", motorTimeoutMs, 100},
                {"headless", mIsHeadless, false},
                {"ref_lat", mGpsLinearizationReferencePoint(0), 42.293195},
                {"ref_lon", mGpsLinearizationReferencePoint(1), -83.7096706},
                {"ref_alt", mGpsLinearizationReferencePoint(2), 0.0},
                {"ref_heading", mGpsLinerizationReferenceHeading, 90.0}};
        ParameterWrapper::declareParameters(this, params);

        try {
            mSaveTask = PeriodicTask{saveRate};
            mSaveHistory = boost::circular_buffer<SaveData>{static_cast<std::size_t>(saveHistory)};
            mMotorTimeoutMs = motorTimeoutMs;
            mEnablePhysics = mIsHeadless;

            mGroundTruthPub = create_publisher<nav_msgs::msg::Odometry>("ground_truth", 1);

            mCmdVelPub = create_publisher<geometry_msgs::msg::Twist>("sim_cmd_vel", 1);

            mIkVelPub = create_publisher<geometry_msgs::msg::Twist>("ik_vel_cmd", 1);

            if (!mIsHeadless) initWindow();

            initPhysics();

            initRender();

            initUrdfsFromParams(DEFAULT_MAP);
            
        } catch (std::exception const& e) {
            RCLCPP_FATAL_STREAM(get_logger(), e.what());
            rclcpp::shutdown();
        }
    }

    auto spinSleep(Clock::time_point const& until) -> void {
        //  See: https://blat-blatnik.github.io/computerBear/making-accurate-sleep-function/
        // Idea: sleep until 1ms before the desired time, then spin until the desired time
        std::this_thread::sleep_until(until - 1ms);
        while (Clock::now() < until);
    }

    auto Simulator::tick() -> void try {
        Clock::time_point begin = Clock::now();
        Clock::duration dt = begin - mLastTickTime;

        mLoopProfiler.beginLoop();

        if (!mIsHeadless) {
            glfwPollEvents();
            // Comments this out while debugging segfaults, otherwise it captures your cursor
            glfwSetInputMode(mWindow.get(), GLFW_CURSOR, mInGui ? GLFW_CURSOR_NORMAL : GLFW_CURSOR_DISABLED);
        }
        mLoopProfiler.measureEvent("GLFW Events");

        userControls(dt);
        mLoopProfiler.measureEvent("Controls");

        if (mEnablePhysics) physicsUpdate(dt);
        mLoopProfiler.measureEvent("Physics");

        renderUpdate();
        mLoopProfiler.measureEvent("Render");

        spinSleep(begin + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<float>{1.0f / mTargetUpdateRate}));
        mLoopProfiler.measureEvent("Sleep");

        mLastTickTime = begin;

    } catch (std::exception const& e) {
        RCLCPP_FATAL_STREAM(get_logger(), e.what());
        rclcpp::shutdown();
    }

    Simulator::~Simulator() {
        if (mImGuiInitialized) {
            ImGui_ImplWGPU_Shutdown();
            ImGui_ImplGlfw_Shutdown();
            ImGui::DestroyContext();
        }
    }

} // namespace mrover


// #include "rclcpp_components/register_node_macro.hpp"
// RCLCPP_COMPONENTS_REGISTER_NODE(mrover::Simulator)

auto main(int argc, char** argv) -> int {
    rclcpp::init(argc, argv);
    rclcpp::executors::SingleThreadedExecutor executor;
    auto simulator = std::make_shared<mrover::Simulator>();
    executor.add_node(simulator);
    while (rclcpp::ok()) {
        executor.spin_some();
        simulator->tick();
    }
    rclcpp::shutdown();
    return EXIT_SUCCESS;
}
