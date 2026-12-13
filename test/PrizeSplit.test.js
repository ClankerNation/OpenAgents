/**
 * Tests for the PrizeSplit hardening (issue #17):
 *  - reentrancy in claimPrize reverts / cannot double-claim
 *  - no dust is lost on integer-division truncation (last winner gets remainder)
 *  - zero-winner finalizeRound reverts
 */
const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("PrizeSplit", function () {
  let prizeSplit, attacker;
  let owner, w1, w2, w3;

  beforeEach(async function () {
    [owner, w1, w2, w3] = await ethers.getSigners();

    const PrizeSplit = await ethers.getContractFactory("PrizeSplit");
    prizeSplit = await PrizeSplit.deploy();
    await prizeSplit.waitForDeployment();

    const ReentrantWinner = await ethers.getContractFactory("ReentrantWinner");
    attacker = await ReentrantWinner.deploy(await prizeSplit.getAddress());
    await attacker.waitForDeployment();
  });

  async function fundAndFinalize(pool, winners) {
    await prizeSplit.fundRound({ value: pool });
    await prizeSplit.finalizeRound(1, winners);
  }

  it("splits the pool evenly when it divides exactly", async function () {
    await fundAndFinalize(10, [w1.address, w2.address]);
    expect(await prizeSplit.getShare(1, w1.address)).to.equal(5n);
    expect(await prizeSplit.getShare(1, w2.address)).to.equal(5n);
  });

  it("credits the rounding dust to the last winner so no dust is lost", async function () {
    // 10 wei across 3 winners: base 3 each, dust 1 -> last winner gets 4
    await fundAndFinalize(10, [w1.address, w2.address, w3.address]);
    expect(await prizeSplit.getShare(1, w1.address)).to.equal(3n);
    expect(await prizeSplit.getShare(1, w2.address)).to.equal(3n);
    expect(await prizeSplit.getShare(1, w3.address)).to.equal(4n);
  });

  it("the sum of all shares always equals the prize pool", async function () {
    await fundAndFinalize(97, [w1.address, w2.address, w3.address]);
    const s1 = await prizeSplit.getShare(1, w1.address);
    const s2 = await prizeSplit.getShare(1, w2.address);
    const s3 = await prizeSplit.getShare(1, w3.address);
    expect(s1 + s2 + s3).to.equal(97n);
  });

  it("reverts when finalizing with zero winners", async function () {
    await prizeSplit.fundRound({ value: 100 });
    await expect(
      prizeSplit.finalizeRound(1, [])
    ).to.be.revertedWith("No winners");
  });

  it("pays the claim and marks it claimed", async function () {
    await fundAndFinalize(100, [w1.address]);

    await expect(prizeSplit.connect(w1).claimPrize(1))
      .to.changeEtherBalance(w1, 100n);

    expect(await prizeSplit.isClaimed(1, w1.address)).to.equal(true);
    await expect(
      prizeSplit.connect(w1).claimPrize(1)
    ).to.be.revertedWith("Already claimed");
  });

  it("blocks reentrancy: the malicious winner cannot double-claim", async function () {
    await fundAndFinalize(500, [await attacker.getAddress()]);

    await attacker.claim(1);

    // The receive() hook attempted re-entry; it must have reverted.
    expect(await attacker.reentryReverted()).to.equal(true);
    // Exactly one payout of the share — not drained.
    expect(await ethers.provider.getBalance(await attacker.getAddress()))
      .to.equal(500n);
  });

  it("zeroes the share on claim so partial states cannot be exploited", async function () {
    await fundAndFinalize(120, [w1.address, w2.address]);
    await prizeSplit.connect(w1).claimPrize(1);
    expect(await prizeSplit.getShare(1, w1.address)).to.equal(0n);
    expect(await ethers.provider.getBalance(await prizeSplit.getAddress()))
      .to.equal(60n); // only w2's unclaimed share remains
  });
});
