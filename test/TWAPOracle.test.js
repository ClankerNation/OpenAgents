/**
 * Tests for the TWAP oracle hardening (issue #88):
 *  - the averaging window is configurable but can never drop below 30 minutes
 *  - only one observation is accepted per block (no same-block manipulation)
 *  - stale prices revert instead of being returned silently
 *  - the cumulative price accumulator is time-weighted and window scoped
 */
const { expect } = require("chai");
const { ethers } = require("hardhat");

const MINUTE = 60;
const MIN_WINDOW = 30 * MINUTE;

describe("TWAPOracle", function () {
  let oracle, recorder;
  let admin, other;

  // Base timestamp all observations are scheduled from
  let base;

  beforeEach(async function () {
    [admin, other] = await ethers.getSigners();

    const TWAPOracle = await ethers.getContractFactory("TWAPOracle");
    oracle = await TWAPOracle.deploy(admin.address);
    await oracle.waitForDeployment();

    const TWAPRecorder = await ethers.getContractFactory("TWAPRecorder");
    recorder = await TWAPRecorder.deploy();
    await recorder.waitForDeployment();

    const latestBlock = await ethers.provider.getBlock("latest");
    base = latestBlock.timestamp + 1000;
  });

  async function recordAt(timestamp, price) {
    await ethers.provider.send("evm_setNextBlockTimestamp", [timestamp]);
    await oracle.recordObservation(price);
  }

  async function observationAt(index) {
    const o = await oracle.observations(index);
    return { timestamp: o[0], priceCumulative: o[1], spotPrice: o[2] };
  }

  describe("window configuration", function () {
    it("defaults to a 30 minute window", async function () {
      expect(await oracle.windowSize()).to.equal(BigInt(MIN_WINDOW));
      expect(await oracle.MIN_WINDOW_SIZE()).to.equal(BigInt(MIN_WINDOW));
    });

    it("lets the admin widen the window", async function () {
      await expect(oracle.connect(admin).setWindowSize(60 * MINUTE))
        .to.emit(oracle, "WindowUpdated").withArgs(BigInt(60 * MINUTE));
      expect(await oracle.windowSize()).to.equal(BigInt(60 * MINUTE));
    });

    it("accepts exactly the 30 minute minimum", async function () {
      await oracle.connect(admin).setWindowSize(MIN_WINDOW);
      expect(await oracle.windowSize()).to.equal(BigInt(MIN_WINDOW));
    });

    it("rejects a window shorter than 30 minutes", async function () {
      await expect(
        oracle.connect(admin).setWindowSize(MIN_WINDOW - 1)
      ).to.be.revertedWith("Window too short");
      expect(await oracle.windowSize()).to.equal(BigInt(MIN_WINDOW));
    });

    it("rejects a window update from a non-admin", async function () {
      await expect(
        oracle.connect(other).setWindowSize(60 * MINUTE)
      ).to.be.revertedWith("Not admin");
    });

    it("keeps the staleness tolerance at or above the window", async function () {
      await expect(
        oracle.connect(admin).setMaxStaleness(MIN_WINDOW - 1)
      ).to.be.revertedWith("Staleness below window");

      await expect(oracle.connect(admin).setMaxStaleness(2 * MIN_WINDOW))
        .to.emit(oracle, "MaxStalenessUpdated").withArgs(BigInt(2 * MIN_WINDOW));
      expect(await oracle.maxStaleness()).to.equal(BigInt(2 * MIN_WINDOW));
    });
  });

  describe("one observation per block", function () {
    it("rejects two observations inside one transaction", async function () {
      await recordAt(base, 1000);

      await expect(
        recorder.recordTwice(await oracle.getAddress(), 1, 2)
      ).to.be.revertedWith("Already observed this block");

      expect(await oracle.getObservationCount()).to.equal(1n);
    });

    it("rejects a second observation landing in the same block", async function () {
      await recordAt(base, 1000);
      expect(await oracle.getObservationCount()).to.equal(1n);

      await ethers.provider.send("evm_setAutomine", [false]);
      await oracle.recordObservation(1000);
      await oracle.recordObservation(2000); // same block number, must revert
      await ethers.provider.send("evm_mine");
      await ethers.provider.send("evm_setAutomine", [true]);

      expect(await oracle.getObservationCount()).to.equal(2n);
      expect((await observationAt(1)).spotPrice).to.equal(1000n);
    });

    it("accepts an observation once the block advances", async function () {
      await recordAt(base, 1000);
      await recordAt(base + 12, 2000);

      expect(await oracle.getObservationCount()).to.equal(2n);
      expect((await observationAt(1)).spotPrice).to.equal(2000n);
    });

    it("rejects a zero price", async function () {
      await expect(oracle.recordObservation(0)).to.be.revertedWith("Zero price");
    });
  });

  describe("staleness", function () {
    beforeEach(async function () {
      await recordAt(base, 100);
      await recordAt(base + 60, 200);
    });

    it("reverts the TWAP once the latest observation is stale", async function () {
      await ethers.provider.send("evm_setNextBlockTimestamp", [base + 60 + MIN_WINDOW + 1]);
      await ethers.provider.send("evm_mine");

      await expect(oracle.getTWAP()).to.be.revertedWith("Stale price");
    });

    it("reverts the latest price once the latest observation is stale", async function () {
      await ethers.provider.send("evm_setNextBlockTimestamp", [base + 60 + MIN_WINDOW + 1]);
      await ethers.provider.send("evm_mine");

      await expect(oracle.getLatestPrice()).to.be.revertedWith("Stale price");
    });

    it("serves the TWAP while the latest observation is within the tolerance", async function () {
      await ethers.provider.send("evm_setNextBlockTimestamp", [base + 60 + MIN_WINDOW]);
      await ethers.provider.send("evm_mine");

      expect(await oracle.getTWAP()).to.be.gt(0n);
      expect(await oracle.getLatestPrice()).to.equal(200n);
    });

    it("honours a widened staleness tolerance", async function () {
      await oracle.connect(admin).setMaxStaleness(2 * MIN_WINDOW);

      await ethers.provider.send("evm_setNextBlockTimestamp", [base + 60 + MIN_WINDOW + 1]);
      await ethers.provider.send("evm_mine");

      expect(await oracle.getTWAP()).to.be.gt(0n);
    });
  });

  describe("cumulative price accumulator", function () {
    it("accumulates each recorded price over the elapsed time", async function () {
      await recordAt(base, 100);
      // First observation carries no accumulated history
      expect((await observationAt(0)).priceCumulative).to.equal(0n);

      await recordAt(base + 600, 200);
      expect((await observationAt(1)).priceCumulative).to.equal(100n * 600n);

      await recordAt(base + 1800, 300);
      expect((await observationAt(2)).priceCumulative).to.equal(100n * 600n + 200n * 1200n);
    });

    it("time-weights the TWAP instead of averaging spot prices", async function () {
      await recordAt(base, 100);
      await recordAt(base + 600, 200);
      await recordAt(base + 1800, 300);

      // (100 * 600 + 200 * 1200) / 1800 = 166 (integer division), not the 200 spot average
      expect(await oracle.getTWAP()).to.equal(166n);
    });

    it("ignores observations older than the window", async function () {
      await recordAt(base, 5000);
      await recordAt(base + 1000, 100);
      await recordAt(base + 3600, 1000);

      // Window starts at base + 1800, so the inflated 5000 preamble is excluded
      expect(await oracle.getTWAP()).to.equal(100n);
    });

    it("follows the reconfigured window", async function () {
      await recordAt(base, 5000);
      await recordAt(base + 1000, 100);
      await recordAt(base + 3600, 1000);

      await oracle.connect(admin).setWindowSize(60 * MINUTE);

      // Window now reaches back to the first observation, so the 5000 preamble counts
      expect(await oracle.getTWAP()).to.equal(
        (5000n * 1000n + 100n * 2600n) / 3600n
      );
    });

    it("requires at least two observations", async function () {
      await expect(oracle.getTWAP()).to.be.revertedWith("Not enough observations");
      await recordAt(base, 100);
      await expect(oracle.getTWAP()).to.be.revertedWith("Not enough observations");
    });
  });
});
