const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("StakingRewards", function () {
  let stakingToken, rewardsToken, staking;
  let owner, user1;
  const initialSupply = ethers.parseEther("1000000");
  const maxSupply = ethers.parseEther("2000000");
  const stakeAmount = ethers.parseEther("100");
  const rewardAmount = ethers.parseEther("700"); // 100 tokens per day for 7 days

  beforeEach(async function () {
    [owner, user1] = await ethers.getSigners();

    const Token = await ethers.getContractFactory("AgentToken");
    stakingToken = await Token.deploy("Stake", "STK", initialSupply, maxSupply);
    rewardsToken = await Token.deploy("Reward", "RWD", initialSupply, maxSupply);

    const Staking = await ethers.getContractFactory("StakingRewards");
    staking = await Staking.deploy(await stakingToken.getAddress(), await rewardsToken.getAddress());

    await stakingToken.transfer(user1.address, stakeAmount);
    await rewardsToken.transfer(await staking.getAddress(), rewardAmount);
    await stakingToken.connect(user1).approve(await staking.getAddress(), stakeAmount);
  });

  it("should accrue rewards after notifyRewardAmount", async function () {
    await staking.notifyRewardAmount(rewardAmount);
    await staking.connect(user1).stake(stakeAmount);

    // Fast forward 1 day
    await ethers.provider.send("evm_increaseTime", [86400]);
    await ethers.provider.send("evm_mine");

    const earned = await staking.earned(user1.address);
    // 700 reward tokens / 7 days = 100 tokens per day
    expect(earned).to.be.closeTo(ethers.parseEther("100"), ethers.parseEther("0.1"));
  });

  it("should not allow unauthorized notifyRewardAmount", async function () {
    await expect(
      staking.connect(user1).notifyRewardAmount(rewardAmount)
    ).to.be.revertedWith("Not owner");
  });

  it("should allow owner to setRewardsDuration after period finish", async function () {
    await staking.notifyRewardAmount(rewardAmount);
    
    await expect(
      staking.setRewardsDuration(86400 * 14)
    ).to.be.revertedWith("Previous rewards period not finished");

    // Fast forward 7 days + 1s
    await ethers.provider.send("evm_increaseTime", [86400 * 7 + 1]);
    await ethers.provider.send("evm_mine");

    await staking.setRewardsDuration(86400 * 14);
    expect(await staking.rewardsDuration()).to.equal(86400 * 14);
  });
});
