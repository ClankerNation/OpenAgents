const { expect } = require("chai");
const { ethers } = require("hardhat");
const { time, loadFixture } = require("@nomicfoundation/hardhat-network-helpers");

describe("Timelock", function () {
  let timelock, admin, user;
  const delay = 2 * 24 * 60 * 60; // 2 days
  const gracePeriod = 14 * 24 * 60 * 60; // 14 days

  async function deployTimelockFixture() {
    [admin, user] = await ethers.getSigners();
    const Timelock = await ethers.getContractFactory("Timelock");
    timelock = await Timelock.deploy(admin.address, delay);
    await timelock.waitForDeployment();
    return { timelock, admin, user };
  }

  it("should deploy with correct admin and delay", async function () {
    await loadFixture(deployTimelockFixture);
    expect(await timelock.admin()).to.equal(admin.address);
    expect(await timelock.delay()).to.equal(delay);
  });

  it("should execute transaction within grace period", async function () {
    await loadFixture(deployTimelockFixture);

    const target = user.address;
    const value = 0;
    const data = "0x";
    const eta = (await time.latest()) + delay;

    const txHash = ethers.id(
      ethers.solidityPacked(
        ["address", "uint256", "bytes", "uint256"],
        [target, value, data, eta]
      )
    );

    await timelock.queueTransaction(target, value, data, eta);

    // Fast forward to just after eta
    await time.increaseTo(eta + 1);

    // Should execute successfully
    await expect(timelock.executeTransaction(target, value, data, eta)).to.not.be.reverted;
  });

  it("should revert with 'stale' when executing after grace period", async function () {
    await loadFixture(deployTimelockFixture);

    const target = user.address;
    const value = 0;
    const data = "0x";
    const eta = (await time.latest()) + delay;

    const txHash = ethers.id(
      ethers.solidityPacked(
        ["address", "uint256", "bytes", "uint256"],
        [target, value, data, eta]
      )
    );

    await timelock.queueTransaction(target, value, data, eta);

    // Fast forward past eta + grace period
    await time.increaseTo(eta + gracePeriod + 1);

    // Should revert with 'stale'
    await expect(timelock.executeTransaction(target, value, data, eta)).to.be.revertedWith(
      "Timelock: tx stale"
    );
  });

  it("should allow admin to cancel queued transaction", async function () {
    await loadFixture(deployTimelockFixture);

    const target = user.address;
    const value = 0;
    const data = "0x";
    const eta = (await time.latest()) + delay;

    const txHash = ethers.id(
      ethers.solidityPacked(
        ["address", "uint256", "bytes", "uint256"],
        [target, value, data, eta]
      )
    );

    await timelock.queueTransaction(target, value, data, eta);

    // Admin cancels the transaction
    await expect(timelock.connect(admin).cancelTransaction(target, value, data, eta)).to.emit(
      timelock,
      "CancelTransaction"
    );

    // Verify transaction is no longer queued
    expect(await timelock.queuedTransactions(txHash)).to.equal(false);
  });

  it("should revert when non-admin tries to cancel transaction", async function () {
    await loadFixture(deployTimelockFixture);

    const target = user.address;
    const value = 0;
    const data = "0x";
    const eta = (await time.latest()) + delay;

    await timelock.queueTransaction(target, value, data, eta);

    // Non-admin tries to cancel
    await expect(
      timelock.connect(user).cancelTransaction(target, value, data, eta)
    ).to.be.revertedWith("Timelock: caller is not admin");
  });
});