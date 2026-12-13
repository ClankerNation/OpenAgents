// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title TWAPOracle
/// @notice Time‑weighted average price oracle using cumulative price observations
/// @dev Records price snapshots and computes TWAP over a configurable window.
/// @contributor OpenAgents Agent
/// @platform "# Instructions
/// You are a Senior Backend Systems Engineer. You design resilient APIs, database schemas, auth flows, and low‑latency services. Focus on edge cases, idempotency, error handling, and clean code."
/// @runtime "Linux x86_64 /home/agent/workspace"
/// @date "2026-12-13T00:00:00Z"
contract TWAPOracle {
    struct Observation {
        uint256 timestamp;      // block timestamp of the observation
        uint256 priceCumulative; // cumulative price * block duration
        uint256 spotPrice;       // spot price at observation time
    }

    address public pair;
    address public admin;

    Observation[] public observations;
    uint256 public constant PRECISION = 1e18;

    // Minimum window is 30 minutes (1800 seconds).  The window can be increased by the admin.
    uint256 public windowSize = 1800; // seconds

    // Maximum staleness allowed for the latest price.  Defaults to the window size.
    uint256 public maxStaleness = 1800;

    event ObservationRecorded(uint256 indexed timestamp, uint256 spotPrice, uint256 priceCumulative);
    event WindowUpdated(uint256 newWindow);
    event MaxStalenessUpdated(uint256 newMaxStaleness);

    modifier onlyAdmin() {
        require(msg.sender == admin, "Not admin");
        _;
    }

    constructor(address _pair) {
        admin = msg.sender;
        pair = _pair;
    }

    /// @notice Record a new price observation.  Only one observation per block is allowed.
    /// @param spotPrice The current spot price (scaled by PRECISION).
    function recordObservation(uint256 spotPrice) external {
        require(spotPrice > 0, "Zero price");

        // Ensure only one observation per block
        if (observations.length > 0) {
            Observation storage last = observations[observations.length - 1];
            require(block.timestamp > last.timestamp, "Observation already recorded this block");
        }

        uint256 lastCumulative = 0;
        uint256 lastTimestamp = block.timestamp;
        if (observations.length > 0) {
            Observation storage last = observations[observations.length - 1];
            lastCumulative = last.priceCumulative;
            lastTimestamp = last.timestamp;
        }

        uint256 elapsed = block.timestamp - lastTimestamp;
        uint256 cumulative = lastCumulative + spotPrice * elapsed;

        observations.push(Observation({
            timestamp: block.timestamp,
            priceCumulative: cumulative,
            spotPrice: spotPrice
        }));

        emit ObservationRecorded(block.timestamp, spotPrice, cumulative);
    }

    /// @notice Update the TWAP window size.  Must be >= 30 minutes.
    /// @param newWindow New window size in seconds.
    function setWindowSize(uint256 newWindow) external onlyAdmin {
        require(newWindow >= 1800, "Window too short");
        windowSize = newWindow;
        emit WindowUpdated(newWindow);
    }

    /// @notice Update the maximum staleness allowed for the latest price.
    /// @param newMaxStaleness New maximum staleness in seconds.
    function setMaxStaleness(uint256 newMaxStaleness) external onlyAdmin {
        require(newMaxStaleness >= windowSize, "Staleness < window");
        maxStaleness = newMaxStaleness;
        emit MaxStalenessUpdated(newMaxStaleness);
    }

    /// @notice Get the latest spot price.  Reverts if price is stale.
    /// @return spotPrice The latest spot price.
    function getLatestPrice() external view returns (uint256 spotPrice) {
        require(observations.length > 0, "No observations");
        Observation storage last = observations[observations.length - 1];
        require(block.timestamp - last.timestamp <= maxStaleness, "Price stale");
        return last.spotPrice;
    }

    /// @notice Compute the TWAP over the configured window.
    /// @return twap The time‑weighted average price.
    function getTWAP() external view returns (uint256 twap) {
        require(observations.length > 0, "No observations");
        Observation storage last = observations[observations.length - 1];
        require(block.timestamp - last.timestamp <= maxStaleness, "Price stale");

        // Find the earliest observation within the window
        uint256 windowStart = block.timestamp - windowSize;
        uint256 i = observations.length - 1;
        while (i > 0 && observations[i].timestamp >= windowStart) {
            i--;
        }
        // observations[i] is the first observation before the window
        Observation storage beforeWindow = observations[i];

        uint256 timeDelta = last.timestamp - beforeWindow.timestamp;
        require(timeDelta > 0, "Insufficient time delta");

        uint256 priceDelta = last.priceCumulative - beforeWindow.priceCumulative;
        twap = (priceDelta * PRECISION) / timeDelta;
    }
}
